from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from asyncio import sleep, to_thread
from datetime import datetime, timezone
from uuid import uuid4

import numpy as np
from sqlalchemy import delete, select

from backend.ai.embeddings import (
    get_local_embedding_model,
    serialize_vector,
    split_sentences,
)
from backend.ai.llm_client import LLMProviderError, LLMRateLimitError, llm_config_from_settings
from backend.ai.llm_judge import LLMEvidence, judge_full_pair, judge_pair
from backend.ai.semantic_match import find_semantic_matches
from backend.config import get_config, resolve_settings_effective
from backend.core.matcher import find_matching_spans
from backend.core.minhash import deserialize_minhash, find_candidate_pairs
from backend.core.scoring import hybrid_similarity_score, risk_band, scoring_weights_from_settings
from backend.core.sections import SECTION_ORDER
from backend.core.topics import cluster_topics
from backend.db.models import (
    AnalysisRun,
    Assignment,
    EmbeddingChunk,
    Setting,
    SimilarityPair,
    Submission,
)
from backend.db.session import get_session_factory
from backend.json_util import json_loads_dict_default
from backend.pipeline.events import publish_assignment_event

_log = logging.getLogger(__name__)
_analysis_locks: dict[str, asyncio.Lock] = {}
_active_analysis_tasks: set[asyncio.Task] = set()
_shutdown_requested = False


async def shutdown_analysis_tasks(timeout: float = 10.0) -> None:
    global _shutdown_requested
    _shutdown_requested = True
    tasks = [task for task in _active_analysis_tasks if not task.done()]
    if not tasks:
        return

    _log.info("Çalışan analiz task'ları durduruluyor: %d", len(tasks))
    for task in tasks:
        task.cancel()

    try:
        await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=timeout)
    except asyncio.TimeoutError:
        _log.warning("Analiz task'ları %s saniyede kapanmadı; süreç kapanışı devam ediyor.", timeout)


async def pause_running_analyses_for_shutdown() -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        assignments = (
            await session.scalars(select(Assignment).where(Assignment.status == "analyzing"))
        ).all()
        runs = (
            await session.scalars(
                select(AnalysisRun).where(AnalysisRun.status.in_(["queued", "running"]))
            )
        ).all()
        if not assignments and not runs:
            return

        for assignment in assignments:
            assignment.status = "paused"
        for run in runs:
            run.status = "paused"
            run.error_message = "Sunucu kapatıldığı için analiz duraklatıldı."
        await session.commit()

        for assignment in assignments:
            publish_assignment_event(assignment.id, _assignment_status_payload(assignment))
        _log.info(
            "Sunucu kapanışı nedeniyle analizler duraklatıldı: assignment=%d run=%d",
            len(assignments),
            len(runs),
        )


async def recover_stale_runs() -> None:
    """On startup: auto-resume assignments that were mid-analysis when server stopped."""
    global _shutdown_requested
    _shutdown_requested = False
    session_factory = get_session_factory()
    async with session_factory() as session:
        stale = (
            await session.scalars(select(Assignment).where(Assignment.status == "analyzing"))
        ).all()
        tasks: list[tuple[str, str, str, bool]] = []
        for assignment in stale:
            run = await session.scalar(
                select(AnalysisRun)
                .where(
                    AnalysisRun.assignment_id == assignment.id,
                    AnalysisRun.status.in_(["running", "queued"]),
                )
                .order_by(AnalysisRun.started_at.desc(), AnalysisRun.created_at.desc())
            )
            if run is None:
                assignment.status = "failed"
            else:
                _log.info(
                    "Sunucu yeniden başlatıldı, analiz kurtarılıyor: assignment_id=%s run_id=%s",
                    assignment.id,
                    run.id,
                )
                tasks.append((assignment.id, run.mode, run.id, bool(run.skip_llm)))
        await session.commit()

    for assignment_id, mode, run_id, skip_llm in tasks:
        asyncio.create_task(
            run_analysis(assignment_id, mode=mode, run_id=run_id, skip_llm=skip_llm, resuming=True)
        )


async def run_analysis_batch(assignment_id: str, run_requests: list[tuple[str, str]]) -> None:
    if not run_requests:
        return

    any_completed = False
    for mode, run_id in run_requests:
        any_completed = (
            await run_analysis(
                assignment_id,
                mode=mode,
                run_id=run_id,
                finalize_assignment=False,
            )
            or any_completed
        )

    session_factory = get_session_factory()
    async with session_factory() as session:
        assignment = await session.get(Assignment, assignment_id)
        if assignment is None:
            return
        assignment.status = "completed" if any_completed else "failed"
        assignment.progress = 1.0 if any_completed else 0.0
        if any_completed:
            assignment.analyzed_at = datetime.now(timezone.utc)
        await session.commit()
        publish_assignment_event(assignment_id, _assignment_status_payload(assignment))


async def run_analysis(
    assignment_id: str,
    mode: str = "hybrid",
    run_id: str | None = None,
    finalize_assignment: bool = True,
    skip_llm: bool = False,
    resuming: bool = False,
) -> bool:
    if _shutdown_requested:
        _log.info("Analiz başlatılmadı; sunucu kapanıyor: assignment_id=%s", assignment_id)
        return False

    lock = _analysis_locks.setdefault(assignment_id, asyncio.Lock())
    if lock.locked():
        _log.warning("Analiz zaten çalışıyor: assignment_id=%s", assignment_id)
        return False

    task = asyncio.current_task()
    if task is not None:
        _active_analysis_tasks.add(task)
    try:
        async with lock:
            return await _run_analysis_unlocked(
                assignment_id,
                mode=mode,
                run_id=run_id,
                finalize_assignment=finalize_assignment,
                skip_llm=skip_llm,
                resuming=resuming,
            )
    except asyncio.CancelledError:
        _log.info("Analiz task iptal edildi: assignment_id=%s", assignment_id)
        raise
    except Exception:
        _log.exception("Analiz task beklenmeyen hata ile sonlandı: assignment_id=%s", assignment_id)
        return False
    finally:
        if task is not None:
            _active_analysis_tasks.discard(task)
        # Drop the lock entry once nobody holds it to keep the dict from
        # growing unbounded as new assignment ids are processed.
        held = _analysis_locks.get(assignment_id)
        if held is not None and not held.locked():
            _analysis_locks.pop(assignment_id, None)


async def _run_analysis_unlocked(
    assignment_id: str,
    mode: str = "hybrid",
    run_id: str | None = None,
    finalize_assignment: bool = True,
    skip_llm: bool = False,
    resuming: bool = False,
) -> bool:
    analysis_mode = _normalize_analysis_mode(mode)
    session_factory = get_session_factory()
    async with session_factory() as session:
        assignment = await session.get(Assignment, assignment_id)
        if assignment is None:
            return False

        assignment.status = "analyzing"
        assignment.progress = 0.05
        await session.commit()
        publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
        _log.info(
            "Analiz başladı: assignment_id=%s — ilerleme ~%%5: "
            "hemen ardından MinHash adayları, embedding (model ilk yükleme/indirme burada uzun sürebilir) ve çift listesi.",
            assignment_id,
        )

        run: AnalysisRun | None = None
        _run_id: str | None = None
        try:
            settings = await _load_settings(session)
            effective = resolve_settings_effective(settings)
            llm_config = llm_config_from_settings(settings)
            run = await _prepare_run(
                session=session,
                assignment_id=assignment_id,
                mode=analysis_mode,
                run_id=run_id,
                effective=effective,
                model=llm_config.model,
                skip_llm=skip_llm,
                resuming=resuming,
            )
            _run_id = run.id

            submissions = (
                await session.scalars(
                    select(Submission)
                    .where(
                        Submission.assignment_id == assignment_id,
                        Submission.included_in_analysis.is_(True),
                    )
                    .order_by(Submission.uploaded_at.asc())
                )
            ).all()

            if len(submissions) < 2:
                _log.info("Gönderi yetersiz (<2), analiz tamamlandı (hızlı çıkış).")
                await _finish_run(session, run, status="completed", progress=1.0, pair_count=0)
                await _finalize_assignment_if_needed(session, assignment, True, finalize_assignment)
                return True

            if analysis_mode == "full_ai":
                completed = await _run_full_ai_analysis(
                    session=session,
                    assignment=assignment,
                    assignment_id=assignment_id,
                    run=run,
                    submissions=submissions,
                    settings=settings,
                    effective=effective,
                    resuming=resuming,
                )
                if not completed:
                    return False
                await _finalize_assignment_if_needed(session, assignment, True, finalize_assignment)
                return True

            signatures = {
                submission.id: deserialize_minhash(submission.minhash_signature)
                for submission in submissions
                if submission.minhash_signature is not None
            }
            submission_map = {submission.id: submission for submission in submissions}

            if len(signatures) < 2:
                _log.info("Gönderi/MinHash yetersiz (<2 imza), analiz tamamlandı (hızlı çıkış).")
                await _finish_run(session, run, status="completed", progress=1.0, pair_count=0)
                await _finalize_assignment_if_needed(session, assignment, True, finalize_assignment)
                return True

            thresholds = effective.get("thresholds", {})
            minhash_threshold = _bounded_float(thresholds.get("minhash_jaccard", 0.15), 0.15)
            embedding_threshold = float(thresholds.get("embedding_cosine", 0.85))
            llm_trigger_minhash = float(thresholds.get("llm_trigger_minhash", 0.15))
            llm_trigger_embedding = float(thresholds.get("llm_trigger_embedding", 0.7))
            section_ngram_threshold = float(thresholds.get("section_ngram", 0.25))
            tfidf_threshold = float(thresholds.get("tfidf_cosine", 0.6))
            scoring = effective.get("scoring", {})
            scoring_weights = scoring_weights_from_settings(scoring)
            risk_low_threshold = float(scoring.get("low_threshold", 0.4))
            risk_high_threshold = float(scoring.get("high_threshold", 0.65))
            _log.info(
                "Eşikler: minhash=%.2f emb=%.2f llm_mh=%.2f llm_emb=%.2f sec_ng=%.2f tfidf=%.2f",
                minhash_threshold,
                embedding_threshold,
                llm_trigger_minhash,
                llm_trigger_embedding,
                section_ngram_threshold,
                tfidf_threshold,
            )
            minhash_lsh_threshold = min(0.2, max(0.05, minhash_threshold))
            _log.info("Gönderi: %d; MinHash imzası olan: %d", len(submissions), len(signatures))
            candidates = find_candidate_pairs(
                signatures,
                lsh_threshold=minhash_lsh_threshold,
                pair_threshold=minhash_threshold,
            )
            minhash_scores = {
                _pair_key(candidate.submission_a, candidate.submission_b): candidate.score
                for candidate in candidates
            }
            _log.info(
                "MinHash aday çifti: %d (LSH eşiği %.2f, Jaccard eşiği %.2f).",
                len(candidates),
                minhash_lsh_threshold,
                minhash_threshold,
            )
            can_llm = bool(llm_config.api_key) and not skip_llm
            if not can_llm:
                _log.info(
                    "LLM katmanı: API anahtarı yok — sadece MinHash + embedding."
                )
            else:
                _log.info(
                    "LLM katmanı: tetik eşiğine göre API çağrıları yapılabilir "
                    "(min %.1f sn aralık, en fazla %d retry).",
                    llm_config.request_delay_seconds,
                    llm_config.max_retries,
                )

            semantic_results = {}
            document_semantic_scores: dict[tuple[str, str], float] = {}
            try:
                t_embed = time.perf_counter()
                semantic_results = await _compute_semantic_results(
                    session=session,
                    submissions=submissions,
                    threshold=embedding_threshold,
                    model_name=effective["embedding"]["local_model"],
                )
                _log.info(
                    "Embedding + anlamsal eşleşme bitti (%.1f s), sonuç çifti: %d",
                    time.perf_counter() - t_embed,
                    len(semantic_results),
                )
            except Exception:
                _log.exception(
                    "Embedding katmanı hata verdi; MinHash sonuçlarıyla devam (embedding atlandı)."
                )
                await session.rollback()
                semantic_results = {}

            try:
                document_semantic_scores = await _compute_document_semantic_scores(
                    submissions,
                    effective["embedding"]["local_model"],
                )
                _log.info(
                    "Doküman-level semantic cosine hesaplandı: %d çift.",
                    len(document_semantic_scores),
                )
            except Exception:
                _log.warning(
                    "Doküman-level semantic hesaplama başarısız, sinyal atlandı.", exc_info=True
                )
                document_semantic_scores = {}

            try:
                t_topic = time.perf_counter()
                topic_assignments = await _compute_topic_assignments(
                    submissions,
                    effective["embedding"]["local_model"],
                    max_k=int(effective.get("clustering", {}).get("max_k", 10)),
                    top_terms=int(effective.get("clustering", {}).get("top_terms", 8)),
                )
                for submission in submissions:
                    topic = topic_assignments.get(submission.id)
                    if topic is None:
                        submission.topic_cluster = None
                        submission.topic_keywords = None
                    else:
                        submission.topic_cluster = topic.cluster
                        submission.topic_keywords = json.dumps(topic.keywords, ensure_ascii=False)
                await session.commit()
                _log.info(
                    "Topic clustering bitti (%.1f s), konu kümesi: %d.",
                    time.perf_counter() - t_topic,
                    len({topic.cluster for topic in topic_assignments.values()}),
                )
            except Exception:
                _log.warning("Topic clustering başarısız, konu etiketi atlandı.", exc_info=True)
                await session.rollback()

            # Section embeddings — batched, reuses already-loaded model (LRU cached)
            section_embs_by_sub: dict[str, dict[str, np.ndarray]] = {}
            try:
                t_sec = time.perf_counter()
                section_embs_by_sub = await _compute_section_embeddings_batch(
                    submissions,
                    effective["embedding"]["local_model"],
                    str(get_config().models_dir),
                )
                n_with_sections = sum(1 for v in section_embs_by_sub.values() if v)
                _log.info(
                    "Bölüm embedding bitti (%.1f s): %d/%d gönderide bölüm tespit edildi.",
                    time.perf_counter() - t_sec,
                    n_with_sections,
                    len(submissions),
                )
            except Exception:
                _log.warning("Bölüm embedding başarısız, bölüm skoru atlandı.", exc_info=True)

            # Section n-gram for ALL pairs — cheap string ops, expands pair_keys
            sections_by_sub = {
                sub.id: json_loads_dict_default(sub.sections_json, {}) for sub in submissions
            }
            section_ngram_pairs: set[tuple[str, str]] = set()
            for idx_a, sub_a in enumerate(submissions):
                for sub_b in submissions[idx_a + 1 :]:
                    secs_a = sections_by_sub[sub_a.id]
                    secs_b = sections_by_sub[sub_b.id]
                    if secs_a and secs_b:
                        max_ng, _ = _max_section_ngram(secs_a, secs_b)
                        if max_ng >= section_ngram_threshold:
                            section_ngram_pairs.add(_pair_key(sub_a.id, sub_b.id))

            if section_ngram_pairs:
                _log.info(
                    "Bölüm n-gram ile %d yeni aday çift eklendi (eşik %.2f).",
                    len(section_ngram_pairs - set(minhash_scores)),
                    section_ngram_threshold,
                )

            # TF-IDF cosine — senkron ve hızlı, to_thread gerektirmez (sparse matrix)
            tfidf_scores: dict[tuple[str, str], float] = {}
            try:
                tfidf_scores = await to_thread(_compute_tfidf_scores, submissions)
                _log.info(
                    "TF-IDF cosine hesaplandı: %d çift (eşik %.2f üzeri aday: %d).",
                    len(tfidf_scores),
                    tfidf_threshold,
                    sum(1 for v in tfidf_scores.values() if v >= tfidf_threshold),
                )
            except Exception:
                _log.warning("TF-IDF hesaplaması başarısız, sinyal atlandı.", exc_info=True)

            tfidf_pairs = {key for key, score in tfidf_scores.items() if score >= tfidf_threshold}

            assignment.progress = max(assignment.progress or 0.0, 0.1)
            await session.commit()
            publish_assignment_event(assignment_id, _assignment_status_payload(assignment))

            all_pair_keys = (
                set(minhash_scores)
                | {
                    key
                    for key, result in semantic_results.items()
                    if result.score >= llm_trigger_embedding or result.strong_match_count >= 3
                }
                | section_ngram_pairs
                | tfidf_pairs
            )

            # Resume: skip pairs already saved in DB for this run
            initial_done_count = 0
            if resuming and run.id:
                done_rows = (
                    await session.execute(
                        select(
                            SimilarityPair.submission_a_id, SimilarityPair.submission_b_id
                        ).where(SimilarityPair.run_id == run.id)
                    )
                ).all()
                done_keys = {_pair_key(r[0], r[1]) for r in done_rows}
                initial_done_count = len(done_keys)
                all_pair_keys -= done_keys
                _log.info(
                    "Resume: %d çift zaten işlendi, %d çift kaldı.",
                    initial_done_count,
                    len(all_pair_keys),
                )

            pair_keys = all_pair_keys
            total_overall = initial_done_count + len(pair_keys)
            total = max(len(pair_keys), 1)
            _log.info(
                "Birleşik çift kümesi: %d (MinHash + embedding + bölüm n-gram + TF-IDF). Adım: %d.",
                len(pair_keys),
                total,
            )
            _progress_log_step = max(1, total // 4)
            llm_disabled_by_rate_limit = False
            llm_disabled_by_provider_error = False
            last_llm_finished_at = 0.0
            await session.refresh(assignment)
            if assignment.status == "paused":
                await _finish_run(session, run, status="paused", progress=run.progress)
                return False
            if assignment.status != "analyzing":
                _log.info(
                    "Analiz iptal edildi/sıfırlandı: assignment_id=%s status=%s",
                    assignment_id,
                    assignment.status,
                )
                await _finish_run(
                    session,
                    run,
                    status="failed",
                    progress=run.progress,
                    error_message="Analiz sıfırlandı veya iptal edildi.",
                )
                return False

            for index, pair_key in enumerate(sorted(pair_keys), start=1):
                await session.refresh(assignment)
                if assignment.status == "paused":
                    _log.info(
                        "Analiz durduruldu: assignment_id=%s (%d/%d)",
                        assignment_id,
                        initial_done_count + index - 1,
                        total_overall,
                    )
                    await _finish_run(
                        session,
                        run,
                        status="paused",
                        progress=run.progress,
                        pair_count=initial_done_count + index - 1,
                    )
                    return False
                if assignment.status == "completed":
                    _log.info(
                        "Analiz yarıda bırakıldı, kısmi sonuçlar korundu: assignment_id=%s (%d/%d çift)",
                        assignment_id,
                        initial_done_count + index - 1,
                        total_overall,
                    )
                    return True
                if assignment.status != "analyzing":
                    _log.info(
                        "Analiz iptal edildi/sıfırlandı: assignment_id=%s status=%s (%d/%d öncesi)",
                        assignment_id,
                        assignment.status,
                        index,
                        total,
                    )
                    await _finish_run(
                        session,
                        run,
                        status="failed",
                        progress=run.progress,
                        error_message="Analiz sıfırlandı veya iptal edildi.",
                    )
                    return False

                submission_a = submission_map[pair_key[0]]
                submission_b = submission_map[pair_key[1]]
                spans = find_matching_spans(
                    submission_a.extracted_text, submission_b.extracted_text
                )
                semantic_result = semantic_results.get(pair_key)
                if semantic_result is not None:
                    spans = (spans + semantic_result.spans)[:70]

                minhash_score = minhash_scores.get(pair_key)
                embedding_score = semantic_result.score if semantic_result is not None else None
                document_semantic_score = document_semantic_scores.get(pair_key)
                tfidf_score = tfidf_scores.get(pair_key)
                chunk_overlap_score = (
                    semantic_result.coverage if semantic_result is not None else None
                )

                # Section-level scoring
                secs_a = sections_by_sub.get(submission_a.id, {})
                secs_b = sections_by_sub.get(submission_b.id, {})
                max_section_semantic = 0.0
                max_section_ngram = 0.0
                max_section_label: str | None = None
                section_breakdown_json: str | None = None
                if secs_a and secs_b:
                    max_section_semantic, max_section_ngram, sec_label, sec_breakdown = (
                        _score_section_pair(
                            secs_a,
                            secs_b,
                            section_embs_by_sub.get(submission_a.id, {}),
                            section_embs_by_sub.get(submission_b.id, {}),
                        )
                    )
                    max_section_label = sec_label or None
                    section_breakdown_json = (
                        json.dumps(sec_breakdown, ensure_ascii=False) if sec_breakdown else None
                    )

                hybrid_score = hybrid_similarity_score(
                    minhash_score=minhash_score,
                    document_semantic_score=document_semantic_score,
                    embedding_score=embedding_score,
                    tfidf_score=tfidf_score,
                    chunk_overlap_score=chunk_overlap_score,
                    max_section_semantic=max_section_semantic,
                    max_section_ngram=max_section_ngram,
                    weights=scoring_weights,
                )

                pair = SimilarityPair(
                    id=str(uuid4()),
                    assignment_id=assignment_id,
                    run_id=run.id,
                    submission_a_id=submission_a.id,
                    submission_b_id=submission_b.id,
                    minhash_score=minhash_score,
                    embedding_score=embedding_score,
                    document_semantic_score=document_semantic_score,
                    tfidf_score=tfidf_score,
                    chunk_overlap_score=chunk_overlap_score,
                    matched_spans=json.dumps(spans, ensure_ascii=False),
                    max_section_semantic=max_section_semantic or None,
                    max_section_ngram=max_section_ngram or None,
                    max_section_label=max_section_label,
                    section_breakdown=section_breakdown_json,
                    hybrid_score=hybrid_score,
                    risk_band=risk_band(
                        hybrid_score,
                        low_threshold=risk_low_threshold,
                        high_threshold=risk_high_threshold,
                    ),
                    reviewed=False,
                    flagged=(
                        (minhash_score or 0) >= minhash_threshold
                        or (embedding_score or 0) >= llm_trigger_embedding
                        or max_section_ngram >= 0.5
                        or (tfidf_score or 0) >= 0.75
                    ),
                )

                if _should_call_llm(
                    can_llm
                    and not llm_disabled_by_rate_limit
                    and not llm_disabled_by_provider_error,
                    minhash_score,
                    embedding_score,
                    llm_trigger_minhash,
                    llm_trigger_embedding,
                    max_section_ngram,
                    tfidf_score,
                ):
                    _log.info(
                        "LLM: çift %d/%d (A=%s B=%s) mh=%s emb=%s tfidf=%s sec_ng=%s[%s]",
                        index,
                        total,
                        submission_map[pair_key[0]].student_name,
                        submission_map[pair_key[1]].student_name,
                        f"{minhash_score:.3f}" if minhash_score is not None else "-",
                        f"{embedding_score:.3f}" if embedding_score is not None else "-",
                        f"{tfidf_score:.3f}" if tfidf_score is not None else "-",
                        f"{max_section_ngram:.3f}",
                        max_section_label or "-",
                    )
                    try:
                        if llm_config.request_delay_seconds > 0 and last_llm_finished_at > 0:
                            elapsed = time.perf_counter() - last_llm_finished_at
                            wait_seconds = llm_config.request_delay_seconds - elapsed
                            if wait_seconds > 0:
                                await sleep(wait_seconds)

                        llm_result = await judge_pair(
                            text_a=_context_text(submission_a.extracted_text, spans, "a"),
                            text_b=_context_text(submission_b.extracted_text, spans, "b"),
                            matched_excerpts=_matched_excerpts(
                                submission_a.extracted_text,
                                submission_b.extracted_text,
                                spans,
                            ),
                            minhash_score=minhash_score,
                            embedding_score=embedding_score,
                            config=llm_config,
                        )
                        pair.llm_category = llm_result.category
                        pair.llm_confidence = llm_result.confidence
                        pair.llm_explanation = llm_result.explanation
                    except LLMRateLimitError:
                        llm_disabled_by_rate_limit = True
                        run.error_message = (
                            "LLM API rate limiti nedeniyle bu hibrit analizde kalan AI çağrıları atlandı."
                        )
                        _log.warning(
                            "LLM API rate limiti devam ediyor; bu analizde kalan LLM "
                            "çağrıları atlanacak, çiftler MinHash/embedding ile kaydedilecek.",
                            exc_info=True,
                        )
                    except LLMProviderError:
                        llm_disabled_by_provider_error = True
                        run.error_message = (
                            "LLM API istemci/ödeme hatası nedeniyle kalan AI çağrıları atlandı."
                        )
                        _log.warning(
                            "LLM API istemci/ödeme hatası verdi; bu hibrit analizde kalan LLM "
                            "çağrıları atlanacak, lokal skorlar kaydedilecek.",
                            exc_info=True,
                        )
                    except Exception:
                        _log.warning(
                            "LLM çağrısı başarısız (çift yine de kaydedilir).", exc_info=True
                        )
                    finally:
                        last_llm_finished_at = time.perf_counter()

                session.add(pair)
                current_done = initial_done_count + index
                new_p = min(0.95, 0.1 + 0.85 * (current_done / max(total_overall, 1)))
                run.progress = new_p
                run.pair_count = current_done
                assignment.progress = new_p
                await session.commit()
                publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
                if index in (1, total) or (total > 1 and index % _progress_log_step == 0):
                    _log.info(
                        "İlerleme: %d/%d adım, progress=%.0f%%",
                        current_done,
                        total_overall,
                        new_p * 100,
                    )

            await _finish_run(
                session, run, status="completed", progress=1.0, pair_count=len(pair_keys)
            )
            await _finalize_assignment_if_needed(session, assignment, True, finalize_assignment)
            _log.info("Analiz bitti: assignment_id=%s", assignment_id)
            return True
        except asyncio.CancelledError:
            _log.info("Analiz iptal edildi, açık transaction geri alınıyor: assignment_id=%s", assignment_id)
            await session.rollback()
            raise
        except Exception as exc:
            error = _friendly_error_message(exc)
            _log.exception("Analiz başarısız: assignment_id=%s (%s)", assignment_id, error)
            await session.rollback()
            assignment = await session.get(Assignment, assignment_id)
            if _run_id is not None:
                run = await session.get(AnalysisRun, _run_id)
                if run is not None:
                    try:
                        await _finish_run(
                            session, run, status="failed", progress=run.progress, error_message=error
                        )
                    except Exception:
                        _log.exception("Analiz hata durumu kaydedilemedi: run_id=%s", _run_id)
                        await session.rollback()
            if assignment is not None and finalize_assignment:
                assignment.status = "failed"
                assignment.progress = 0.0
                try:
                    await session.commit()
                    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
                except Exception:
                    _log.exception("Ödev hata durumu kaydedilemedi: assignment_id=%s", assignment_id)
                    await session.rollback()
            return False


class _AdaptiveLLMLimiter:
    """Concurrency limiter that shrinks on rate limit and ramps back up on sustained success.

    Why: full_ai analysis fires thousands of LLM calls; sequential is slow but parallel
    risks 429s. The limiter lets multiple workers fire concurrently up to `capacity`,
    halves capacity on 429 and applies a cooldown, then grows capacity by 1 after every
    `ramp_after` successful calls.
    """

    def __init__(self, initial: int, min_cap: int, max_cap: int, ramp_after: int = 20) -> None:
        self.capacity = max(1, min(initial, max_cap))
        self.min_cap = max(1, min_cap)
        self.max_cap = max(self.min_cap, max_cap)
        self.ramp_after = max(5, ramp_after)
        self.in_flight = 0
        self.cond = asyncio.Condition()
        self.cooldown_until = 0.0
        self.consecutive_success = 0

    async def acquire(self) -> None:
        async with self.cond:
            while True:
                now = time.monotonic()
                wait = self.cooldown_until - now
                if wait > 0:
                    try:
                        await asyncio.wait_for(self.cond.wait(), timeout=wait)
                    except asyncio.TimeoutError:
                        pass
                    continue
                if self.in_flight < self.capacity:
                    self.in_flight += 1
                    return
                await self.cond.wait()

    async def release_success(self) -> None:
        async with self.cond:
            self.in_flight -= 1
            self.consecutive_success += 1
            if self.consecutive_success >= self.ramp_after and self.capacity < self.max_cap:
                self.capacity += 1
                self.consecutive_success = 0
                _log.info("Tam AI: eşzamanlılık %d'e yükseltildi.", self.capacity)
            self.cond.notify_all()

    async def release_rate_limited(self, retry_after: float) -> None:
        async with self.cond:
            self.in_flight -= 1
            old = self.capacity
            self.capacity = max(self.min_cap, self.capacity // 2)
            cooldown = max(retry_after, 1.0)
            self.cooldown_until = max(self.cooldown_until, time.monotonic() + cooldown)
            self.consecutive_success = 0
            _log.warning(
                "Tam AI: rate limit, eşzamanlılık %d→%d, %.1fs cooldown.",
                old,
                self.capacity,
                cooldown,
            )
            self.cond.notify_all()

    async def release_error(self) -> None:
        async with self.cond:
            self.in_flight -= 1
            self.consecutive_success = 0
            self.cond.notify_all()


async def _run_full_ai_analysis(
    *,
    session,
    assignment: Assignment,
    assignment_id: str,
    run: AnalysisRun,
    submissions: list[Submission],
    settings: dict,
    effective: dict,
    resuming: bool = False,
) -> bool:
    llm_config = llm_config_from_settings(settings)
    if not llm_config.api_key:
        raise RuntimeError("Tam AI analizi için LLM API key gerekli.")

    llm_cfg = effective.get("llm", {}) or {}
    max_chars = max(
        1000, _positive_int(llm_cfg.get("full_ai_max_chars_per_submission"), default=12000)
    )
    target_concurrency = _positive_int(llm_cfg.get("full_ai_concurrency"), default=4)
    target_concurrency = max(1, min(target_concurrency, 16))

    all_pair_keys = [
        _pair_key(submission_a.id, submission_b.id)
        for index, submission_a in enumerate(submissions)
        for submission_b in submissions[index + 1 :]
    ]
    submission_map = {submission.id: submission for submission in submissions}
    total_overall = max(len(all_pair_keys), 1)

    initial_done_count = 0
    if resuming and run.id:
        done_rows = (
            await session.execute(
                select(SimilarityPair.submission_a_id, SimilarityPair.submission_b_id).where(
                    SimilarityPair.run_id == run.id
                )
            )
        ).all()
        done_keys = {_pair_key(r[0], r[1]) for r in done_rows}
        initial_done_count = len(done_keys)
        all_pair_keys = [pk for pk in all_pair_keys if pk not in done_keys]
        _log.info(
            "Tam AI resume: %d çift zaten işlendi, %d çift kaldı.",
            initial_done_count,
            len(all_pair_keys),
        )

    pair_keys = all_pair_keys
    remaining = len(pair_keys)
    progress_log_step = max(1, total_overall // 4)

    _log.info(
        "Tam AI analizi başladı: %d dosya, %d çift, eşzamanlılık=%d (metin limiti: %d karakter).",
        len(submissions),
        total_overall,
        target_concurrency,
        max_chars,
    )

    if not resuming:
        assignment.progress = 0.05
        await session.commit()
    publish_assignment_event(assignment_id, _assignment_status_payload(assignment))

    if remaining == 0:
        await _finish_run(
            session, run, status="completed", progress=1.0, pair_count=initial_done_count
        )
        _log.info("Tam AI analizi bitti (kalan iş yok): assignment_id=%s", assignment_id)
        return True

    limiter = _AdaptiveLLMLimiter(
        initial=target_concurrency,
        min_cap=1,
        max_cap=target_concurrency,
    )
    work_queue: asyncio.Queue[tuple[str, str] | None] = asyncio.Queue()
    result_queue: asyncio.Queue = asyncio.Queue()
    for pk in pair_keys:
        work_queue.put_nowait(pk)

    stop_event = asyncio.Event()

    async def worker() -> None:
        # Blocks on work_queue.get(); coordinator cancels these tasks on shutdown.
        # A `None` sentinel also signals clean exit.
        while True:
            item = await work_queue.get()
            if item is None or stop_event.is_set():
                return
            pk = item
            sub_a = submission_map[pk[0]]
            sub_b = submission_map[pk[1]]
            text_a, a_trunc = _truncate_for_full_ai(sub_a.extracted_text, max_chars)
            text_b, b_trunc = _truncate_for_full_ai(sub_b.extracted_text, max_chars)

            await limiter.acquire()
            if stop_event.is_set():
                await limiter.release_error()
                return
            try:
                llm_result = await judge_full_pair(
                    name_a="Submission A",
                    text_a=text_a,
                    a_truncated=a_trunc,
                    name_b="Submission B",
                    text_b=text_b,
                    b_truncated=b_trunc,
                    config=llm_config,
                )
            except LLMRateLimitError as exc:
                retry_after = exc.retry_after_seconds or 30.0
                await limiter.release_rate_limited(retry_after)
                work_queue.put_nowait(pk)  # retry after cooldown
                continue
            except LLMProviderError as exc:
                # Auth/payment/4xx — global problem, can't be recovered by retry.
                await limiter.release_error()
                await result_queue.put(("error", pk, None, exc))
                return
            except Exception as exc:
                # Transient (timeout, exhausted retries, parse failure). Skip
                # this pair but keep the worker alive so a single bad call
                # doesn't kill the whole analysis.
                _log.warning(
                    "Tam AI: çift atlandı (%s/%s): %s", pk[0], pk[1], exc, exc_info=True
                )
                await limiter.release_error()
                await result_queue.put(("skip", pk, None, exc))
                continue
            await limiter.release_success()
            await result_queue.put(("ok", pk, llm_result, None))

    workers = [asyncio.create_task(worker()) for _ in range(target_concurrency)]

    completed = 0
    fatal_error: Exception | None = None
    early_status: str | None = None  # 'paused' | 'completed_kept' | 'cancelled'

    try:
        while completed < remaining:
            await session.refresh(assignment)
            if assignment.status == "paused":
                early_status = "paused"
                break
            if assignment.status == "completed":
                early_status = "completed_kept"
                break
            if assignment.status != "analyzing":
                early_status = "cancelled"
                break

            try:
                kind, pk, payload, err = await asyncio.wait_for(result_queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                # check if all workers exited and queue drained → done
                if all(w.done() for w in workers) and result_queue.empty() and work_queue.empty():
                    break
                continue

            if kind == "error":
                fatal_error = err
                break

            if kind == "skip":
                completed += 1
                # Surface the partial-failure state on the run row, but only
                # write it once so we don't churn on every skipped pair.
                if not run.error_message:
                    run.error_message = f"Bazı çiftler hata nedeniyle atlandı: {err}"
                continue

            llm_result = payload
            sub_a = submission_map[pk[0]]
            sub_b = submission_map[pk[1]]
            spans = _spans_from_llm_evidence(
                sub_a.extracted_text,
                sub_b.extracted_text,
                llm_result.evidence,
            )
            pair = SimilarityPair(
                id=str(uuid4()),
                assignment_id=assignment_id,
                run_id=run.id,
                submission_a_id=sub_a.id,
                submission_b_id=sub_b.id,
                minhash_score=None,
                embedding_score=None,
                matched_spans=json.dumps(spans, ensure_ascii=False),
                reviewed=False,
                flagged=_is_llm_suspicious(llm_result.category, llm_result.confidence),
                llm_category=llm_result.category,
                llm_confidence=llm_result.confidence,
                llm_explanation=llm_result.explanation,
            )
            session.add(pair)
            completed += 1
            current_done = initial_done_count + completed
            new_progress = min(0.95, 0.05 + 0.9 * (current_done / total_overall))
            run.progress = new_progress
            run.pair_count = current_done
            assignment.progress = new_progress

            # Batch commits every 5 pairs (or on the last one) to reduce SQLite contention.
            if completed % 5 == 0 or completed == remaining:
                await session.commit()
                publish_assignment_event(assignment_id, _assignment_status_payload(assignment))

            if current_done in (1, total_overall) or (
                total_overall > 1 and current_done % progress_log_step == 0
            ):
                _log.info(
                    "Tam AI ilerleme: %d/%d çift, progress=%.0f%%",
                    current_done,
                    total_overall,
                    new_progress * 100,
                )
    finally:
        stop_event.set()
        for w in workers:
            if not w.done():
                w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        current_task = asyncio.current_task()
        if current_task is not None and current_task.cancelling():
            await session.rollback()
        else:
            # flush any uncommitted work
            await session.commit()

    if fatal_error is not None:
        _log.error("Tam AI analizi LLM hatası nedeniyle durduruldu: %s", fatal_error)
        await _finish_run(
            session, run, status="failed", progress=run.progress, error_message=str(fatal_error)
        )
        return False

    if early_status == "paused":
        _log.info(
            "Tam AI analizi durduruldu: assignment_id=%s (%d/%d)",
            assignment_id,
            initial_done_count + completed,
            total_overall,
        )
        await _finish_run(
            session,
            run,
            status="paused",
            progress=run.progress,
            pair_count=initial_done_count + completed,
        )
        return False
    if early_status == "completed_kept":
        _log.info(
            "Tam AI analizi yarıda bırakıldı, kısmi sonuçlar korundu: assignment_id=%s (%d/%d)",
            assignment_id,
            initial_done_count + completed,
            total_overall,
        )
        return True
    if early_status == "cancelled":
        _log.info(
            "Tam AI analizi iptal edildi/sıfırlandı: assignment_id=%s status=%s",
            assignment_id,
            assignment.status,
        )
        await _finish_run(
            session,
            run,
            status="failed",
            progress=run.progress,
            error_message="Analiz sıfırlandı veya iptal edildi.",
        )
        return False

    await _finish_run(
        session, run, status="completed", progress=1.0, pair_count=initial_done_count + completed
    )
    _log.info("Tam AI analizi bitti: assignment_id=%s", assignment_id)
    return True


async def _prepare_run(
    *,
    session,
    assignment_id: str,
    mode: str,
    run_id: str | None,
    effective: dict,
    model: str,
    skip_llm: bool = False,
    resuming: bool = False,
) -> AnalysisRun:
    run = await session.get(AnalysisRun, run_id) if run_id else None
    if run is None:
        run = AnalysisRun(
            id=run_id or str(uuid4()),
            assignment_id=assignment_id,
            mode=mode,
        )
        session.add(run)

    run.mode = mode
    run.status = "running"
    run.skip_llm = skip_llm
    run.model = model
    run.settings_snapshot = json.dumps(effective, ensure_ascii=False)
    run.error_message = None
    run.completed_at = None

    if not resuming:
        run.progress = 0.05
        run.pair_count = 0
        run.started_at = datetime.now(timezone.utc)
        await session.execute(delete(SimilarityPair).where(SimilarityPair.run_id == run.id))

    await session.commit()
    return run


async def _finish_run(
    session,
    run: AnalysisRun,
    *,
    status: str,
    progress: float,
    pair_count: int | None = None,
    error_message: str | None = None,
) -> None:
    run.status = status
    run.progress = progress
    if pair_count is not None:
        run.pair_count = pair_count
    if error_message is not None or status == "failed":
        run.error_message = error_message
    run.completed_at = datetime.now(timezone.utc)
    await session.commit()


async def _finalize_assignment_if_needed(
    session,
    assignment: Assignment,
    completed: bool,
    finalize_assignment: bool,
) -> None:
    if not finalize_assignment:
        return
    assignment.status = "completed" if completed else "failed"
    assignment.progress = 1.0 if completed else 0.0
    if completed:
        assignment.analyzed_at = datetime.now(timezone.utc)
    await session.commit()
    publish_assignment_event(assignment.id, _assignment_status_payload(assignment))


def _friendly_error_message(exc: Exception) -> str:
    if isinstance(exc, LLMProviderError):
        return str(exc)
    if isinstance(exc, LLMRateLimitError):
        return (
            "LLM API rate limiti aşıldı; daha sonra tekrar deneyin veya çağrı aralığını artırın."
        )
    message = str(exc).strip()
    return message or "Analiz beklenmeyen bir hata nedeniyle tamamlanamadı."


def _pair_key(left: str, right: str) -> tuple[str, str]:
    first, second = sorted((left, right))
    return first, second


def _assignment_status_payload(assignment: Assignment) -> dict:
    return {
        "id": assignment.id,
        "status": assignment.status,
        "progress": assignment.progress,
        "analyzed_at": assignment.analyzed_at.isoformat() if assignment.analyzed_at else None,
    }


async def _load_settings(session) -> dict:
    rows = (await session.scalars(select(Setting))).all()
    return {row.key: json_loads_dict_default(row.value, {}) for row in rows}


async def _compute_semantic_results(
    session,
    submissions: list[Submission],
    threshold: float,
    model_name: str,
):
    cache_dir = str(get_config().models_dir)
    _log.info(
        "Embedding modeli: %s (ilk cümle vektöründe ağır yükleme/indirme; sentence_transformers logu üstte görünür).",
        model_name,
    )
    model = get_local_embedding_model(model_name, cache_dir)
    chunks_by_submission = {
        submission.id: split_sentences(submission.extracted_text) for submission in submissions
    }
    for sub in submissions:
        n = len(chunks_by_submission[sub.id])
        _log.info("  + %s: %d cümle (>=5 kelime)", sub.student_name or sub.filename, n)
    vectors_by_submission = {}
    embedding_rows = []
    n_sub = len(submissions)

    for i, submission in enumerate(submissions, start=1):
        chunks = chunks_by_submission[submission.id]
        t_enc = time.perf_counter()
        _log.info(
            "Vektörleştirme [%d/%d]: %s | %d cümle (CPU, uzun metin yavaş olabilir)…",
            i,
            n_sub,
            submission.student_name or submission.filename,
            len(chunks),
        )
        vectors = await to_thread(model.encode, [chunk.text for chunk in chunks])
        _log.info("  -> tamam (%.1f s)", time.perf_counter() - t_enc)
        vectors_by_submission[submission.id] = vectors
        for chunk, vector in zip(chunks, vectors, strict=False):
            embedding_rows.append(
                (
                    submission.id,
                    chunk.sentence_index,
                    chunk.text,
                    chunk.char_start,
                    chunk.char_end,
                    serialize_vector(vector),
                )
            )

    submission_ids = [submission.id for submission in submissions]
    await session.execute(
        delete(EmbeddingChunk).where(EmbeddingChunk.submission_id.in_(submission_ids))
    )
    for submission_id, sentence_index, sentence_text, char_start, char_end, embedding in embedding_rows:
        session.add(
            EmbeddingChunk(
                submission_id=submission_id,
                sentence_index=sentence_index,
                sentence_text=sentence_text,
                char_start=char_start,
                char_end=char_end,
                embedding=embedding,
            )
        )
    await session.commit()
    n_pairs_oe = max(1, len(submissions) * (len(submissions) - 1) // 2)
    _log.info(
        "Anlamsal cosines: %d gönderi çifti karşılaştırılıyor (embedding benzerliği)…", n_pairs_oe
    )

    results = {}
    for index, submission_a in enumerate(submissions):
        for submission_b in submissions[index + 1 :]:
            chunks_a = chunks_by_submission[submission_a.id]
            chunks_b = chunks_by_submission[submission_b.id]
            vectors_a = vectors_by_submission[submission_a.id]
            vectors_b = vectors_by_submission[submission_b.id]
            results[_pair_key(submission_a.id, submission_b.id)] = find_semantic_matches(
                chunks_a,
                vectors_a,
                chunks_b,
                vectors_b,
                threshold=threshold,
            )
    return results


async def _compute_topic_assignments(
    submissions: list[Submission],
    model_name: str,
    *,
    max_k: int = 10,
    top_terms: int = 8,
):
    if not submissions:
        return {}
    model = get_local_embedding_model(model_name, str(get_config().models_dir))
    texts = [submission.extracted_text or "" for submission in submissions]
    vectors = await to_thread(model.encode, texts)
    return await to_thread(
        cluster_topics,
        [submission.id for submission in submissions],
        texts,
        vectors,
        max_k=max_k,
        top_terms=top_terms,
    )


async def _compute_document_semantic_scores(
    submissions: list[Submission],
    model_name: str,
) -> dict[tuple[str, str], float]:
    if len(submissions) < 2:
        return {}
    model = get_local_embedding_model(model_name, str(get_config().models_dir))
    texts = [submission.extracted_text or "" for submission in submissions]
    vectors = await to_thread(model.encode, texts)
    values = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normalized = values / norms
    matrix = np.matmul(normalized, normalized.T)
    result: dict[tuple[str, str], float] = {}
    for i, submission_a in enumerate(submissions):
        for j, submission_b in enumerate(submissions[i + 1 :], start=i + 1):
            result[_pair_key(submission_a.id, submission_b.id)] = round(float(matrix[i, j]), 4)
    return result


def _should_call_llm(
    can_llm: bool,
    minhash_score: float | None,
    embedding_score: float | None,
    minhash_threshold: float,
    embedding_threshold: float,
    section_ngram: float = 0.0,
    tfidf_score: float | None = None,
) -> bool:
    if not can_llm:
        return False
    return (
        (minhash_score or 0) >= minhash_threshold
        or (embedding_score or 0) >= embedding_threshold
        or section_ngram >= 0.5
        or (tfidf_score or 0) >= 0.75
    )


def _bounded_float(value, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(0.0, min(1.0, parsed))


def _normalize_analysis_mode(mode: str) -> str:
    return "full_ai" if mode == "full_ai" else "hybrid"


def _positive_int(value, default: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(1, parsed)


def _truncate_for_full_ai(text: str, max_chars: int) -> tuple[str, bool]:
    cleaned = (text or "").strip()
    if len(cleaned) <= max_chars:
        return cleaned, False

    marker = "\n\n[... METIN KISALTILDI: bas ve son kisim birlikte gonderildi ...]\n\n"
    available = max(1000, max_chars - len(marker))
    head = int(available * 0.65)
    tail = available - head
    return f"{cleaned[:head]}{marker}{cleaned[-tail:]}", True


def _spans_from_llm_evidence(
    text_a: str,
    text_b: str,
    evidence: tuple[LLMEvidence, ...],
    max_spans: int = 24,
) -> list[dict[str, int | str | float]]:
    spans: list[dict[str, int | str | float]] = []
    seen: set[tuple[int, int, int, int, str]] = set()
    for item in evidence:
        if len(spans) >= max_spans:
            break
        a_location = _locate_excerpt(text_a, item.text_a)
        b_location = _locate_excerpt(text_b, item.text_b)
        if a_location is None or b_location is None:
            continue
        kind = item.kind if item.kind in {"exact", "semantic", "mixed"} else "semantic"
        key = (*a_location, *b_location, kind)
        if key in seen:
            continue
        seen.add(key)
        spans.append(
            {
                "a_start": a_location[0],
                "a_end": a_location[1],
                "b_start": b_location[0],
                "b_end": b_location[1],
                "kind": kind,
            }
        )
    return spans


def _locate_excerpt(text: str, excerpt: str) -> tuple[int, int] | None:
    needle = _clean_excerpt(excerpt)
    if len(needle) < 12:
        return None

    index = text.find(needle)
    if index >= 0:
        return index, index + len(needle)

    lower_index = text.lower().find(needle.lower())
    if lower_index >= 0:
        return lower_index, lower_index + len(needle)

    tokens = [token for token in re.split(r"\s+", needle) if token]
    if len(tokens) < 3:
        return None

    pattern = r"\s+".join(re.escape(token) for token in tokens[:80])
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if match:
        return match.start(), match.end()
    return None


def _clean_excerpt(excerpt: str) -> str:
    return re.sub(r"\s+", " ", excerpt).strip(" \t\r\n\"'“”‘’")


def _is_llm_suspicious(category: str, confidence: float) -> bool:
    return category == "kelime_kopya" or (category == "paraphrase" and confidence >= 0.6)


def _context_text(
    text: str, spans: list[dict], side: str, radius: int = 200, max_chars: int = 3000
) -> str:
    if not spans:
        return text[:max_chars]
    pieces: list[str] = []
    for span in spans[:8]:
        start = max(0, int(span[f"{side}_start"]) - radius)
        end = min(len(text), int(span[f"{side}_end"]) + radius)
        pieces.append(text[start:end].strip())
    joined = "\n\n---\n\n".join(piece for piece in pieces if piece)
    return joined[:max_chars] if joined else text[:max_chars]


def _matched_excerpts(text_a: str, text_b: str, spans: list[dict], max_items: int = 8) -> str:
    excerpts: list[str] = []
    for span in spans[:max_items]:
        excerpt_a = text_a[int(span["a_start"]) : int(span["a_end"])].strip()
        excerpt_b = text_b[int(span["b_start"]) : int(span["b_end"])].strip()
        kind = span.get("kind", "match")
        excerpts.append(f"[{kind}]\nA: {excerpt_a}\nB: {excerpt_b}")
    return "\n\n".join(excerpts)


# ---------------------------------------------------------------------------
# Section-level analysis helpers
# ---------------------------------------------------------------------------


def _ngram_jaccard_texts(text_a: str, text_b: str, n: int = 5) -> float:
    tokens_a = text_a.lower().split()
    tokens_b = text_b.lower().split()

    def ngrams(tokens: list[str]) -> set[str]:
        return (
            {" ".join(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}
            if len(tokens) >= n
            else set()
        )

    a = ngrams(tokens_a)
    b = ngrams(tokens_b)
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def _max_section_ngram(
    sections_a: dict[str, str],
    sections_b: dict[str, str],
    ngram_n: int = 5,
) -> tuple[float, str]:
    """Return (max_ngram_jaccard, section_label) across shared sections."""
    best_ng = 0.0
    best_label = ""
    for name in SECTION_ORDER:
        if name not in sections_a or name not in sections_b:
            continue
        ng = _ngram_jaccard_texts(sections_a[name], sections_b[name], ngram_n)
        if ng > best_ng:
            best_ng = ng
            best_label = name
    return best_ng, best_label


async def _compute_section_embeddings_batch(
    submissions: list[Submission],
    model_name: str,
    cache_dir: str,
) -> dict[str, dict[str, np.ndarray]]:
    """Embed each detected section for every submission in one batched call.

    Returns {submission_id -> {section_name -> unit-normalized float32 vector}}.
    The embedding model is LRU-cached so this reuses the already-loaded model.
    """
    model = get_local_embedding_model(model_name, cache_dir)
    result: dict[str, dict[str, np.ndarray]] = {sub.id: {} for sub in submissions}

    flat_texts: list[str] = []
    flat_keys: list[tuple[str, str]] = []
    for sub in submissions:
        sections: dict[str, str] = json_loads_dict_default(sub.sections_json, {})
        for name in SECTION_ORDER:
            text = sections.get(name, "").strip()
            if len(text) > 30:
                flat_texts.append(text)
                flat_keys.append((sub.id, name))

    if not flat_texts:
        return result

    vecs = await to_thread(model.encode, flat_texts)
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    normalized = (vecs / norms).astype(np.float32)

    for (sub_id, name), vec in zip(flat_keys, normalized):
        result[sub_id][name] = vec

    return result


def _compute_tfidf_scores(submissions: list[Submission]) -> dict[tuple[str, str], float]:
    """Compute TF-IDF cosine similarity for all submission pairs (synchronous, sparse)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    if len(submissions) < 2:
        return {}

    texts = [sub.extracted_text or "" for sub in submissions]
    ids = [sub.id for sub in submissions]

    vectorizer = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 2),
        min_df=1,
        max_df=0.95,
        sublinear_tf=True,
    )
    try:
        matrix = vectorizer.fit_transform(texts)
    except ValueError:
        return {}

    sim_matrix = cosine_similarity(matrix)
    result: dict[tuple[str, str], float] = {}
    n = len(submissions)
    for i in range(n):
        for j in range(i + 1, n):
            result[_pair_key(ids[i], ids[j])] = float(sim_matrix[i, j])
    return result


def _score_section_pair(
    sections_a: dict[str, str],
    sections_b: dict[str, str],
    section_embs_a: dict[str, np.ndarray],
    section_embs_b: dict[str, np.ndarray],
    ngram_n: int = 5,
) -> tuple[float, float, str, list[dict]]:
    """Compute per-section similarity for a pair.

    Returns (max_section_semantic, max_section_ngram, max_label, per_section_breakdown).
    max_label is the section with the highest n-gram Jaccard (most actionable for the
    instructor: "section X was copied verbatim").
    """
    shared = [s for s in SECTION_ORDER if s in sections_a and s in sections_b]
    if not shared:
        return 0.0, 0.0, "", []

    per_section: list[dict] = []
    sem_values: list[float] = []
    ng_values: list[float] = []

    for name in shared:
        ea = section_embs_a.get(name)
        eb = section_embs_b.get(name)
        sem = float(np.dot(ea, eb)) if ea is not None and eb is not None else 0.0
        ng = _ngram_jaccard_texts(sections_a.get(name, ""), sections_b.get(name, ""), ngram_n)
        per_section.append({"section": name, "semantic": round(sem, 4), "ngram": round(ng, 4)})
        sem_values.append(sem)
        ng_values.append(ng)

    if not sem_values:
        return 0.0, 0.0, "", per_section

    max_sem = max(sem_values)
    max_ng = max(ng_values)
    max_ng_label = shared[int(np.argmax(ng_values))] if ng_values else ""
    max_sem_label = shared[int(np.argmax(sem_values))]
    label = max_ng_label if max_ng > 0.1 else max_sem_label
    return max_sem, max_ng, label, per_section
