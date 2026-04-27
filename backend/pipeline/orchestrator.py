from __future__ import annotations

import json
import logging
import time
from asyncio import sleep, to_thread
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import delete, select

from backend.ai.embeddings import (
    get_local_embedding_model,
    serialize_vector,
    split_sentences,
)
from backend.ai.llm_client import LLMRateLimitError, llm_config_from_settings
from backend.ai.llm_judge import judge_pair
from backend.ai.semantic_match import find_semantic_matches
from backend.config import get_config, resolve_settings_effective
from backend.core.matcher import find_matching_spans
from backend.core.minhash import deserialize_minhash, find_candidate_pairs
from backend.db.models import Assignment, EmbeddingChunk, Setting, SimilarityPair, Submission
from backend.db.session import get_session_factory
from backend.pipeline.events import publish_assignment_event

_log = logging.getLogger(__name__)


async def run_analysis(assignment_id: str) -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        assignment = await session.get(Assignment, assignment_id)
        if assignment is None:
            return

        assignment.status = "analyzing"
        assignment.progress = 0.05
        await session.commit()
        publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
        _log.info(
            "Analiz başladı: assignment_id=%s — ilerleme ~%%5: "
            "hemen ardından MinHash adayları, embedding (model ilk yükleme/indirme burada uzun sürebilir) ve çift listesi.",
            assignment_id,
        )

        try:
            submissions = (
                await session.scalars(
                    select(Submission)
                    .where(Submission.assignment_id == assignment_id)
                    .order_by(Submission.uploaded_at.asc())
                )
            ).all()

            await session.execute(delete(SimilarityPair).where(SimilarityPair.assignment_id == assignment_id))
            await session.commit()

            signatures = {
                submission.id: deserialize_minhash(submission.minhash_signature)
                for submission in submissions
                if submission.minhash_signature is not None
            }
            submission_map = {submission.id: submission for submission in submissions}

            if len(signatures) < 2:
                _log.info("Gönderi/MinHash yetersiz (<2 imza), analiz tamamlandı (hızlı çıkış).")
                assignment.status = "completed"
                assignment.progress = 1.0
                assignment.analyzed_at = datetime.now(timezone.utc)
                await session.commit()
                publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
                return

            settings = await _load_settings(session)
            effective = resolve_settings_effective(settings)
            thresholds = effective.get("thresholds", {})
            minhash_threshold = _bounded_float(thresholds.get("minhash_jaccard", 0.3), 0.3)
            embedding_threshold = float(thresholds.get("embedding_cosine", 0.85))
            llm_trigger_minhash = float(thresholds.get("llm_trigger_minhash", 0.3))
            llm_trigger_embedding = float(thresholds.get("llm_trigger_embedding", 0.7))
            _log.info(
                "Eşikler: minhash_jaccard=%.2f, embedding_cosine=%.2f, llm_tetik_minhash=%.2f, llm_tetik_embedding=%.2f",
                minhash_threshold,
                embedding_threshold,
                llm_trigger_minhash,
                llm_trigger_embedding,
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
            llm_config = llm_config_from_settings(settings)
            can_llm = bool(llm_config.api_key)
            if not can_llm:
                _log.info("LLM katmanı: API anahtarı yok (OpenRouter) — sadece MinHash + embedding.")
            else:
                _log.info(
                    "LLM katmanı: tetik eşiğine göre OpenRouter çağrıları yapılabilir "
                    "(min %.1f sn aralık, en fazla %d retry).",
                    llm_config.request_delay_seconds,
                    llm_config.max_retries,
                )

            semantic_results = {}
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

            assignment.progress = max(assignment.progress or 0.0, 0.1)
            await session.commit()
            publish_assignment_event(assignment_id, _assignment_status_payload(assignment))

            pair_keys = set(minhash_scores) | {
                key
                for key, result in semantic_results.items()
                if result.score >= llm_trigger_embedding or result.strong_match_count >= 3
            }
            total = max(len(pair_keys), 1)
            _log.info(
                "Birleşik çift kümesi: %d (MinHash + embedding eşiği). Parça işleme: %d adım.",
                len(pair_keys),
                total,
            )
            _progress_log_step = max(1, total // 4)
            llm_disabled_by_rate_limit = False
            last_llm_finished_at = 0.0
            await session.refresh(assignment)
            if assignment.status != "analyzing":
                _log.info(
                    "Analiz iptal edildi/sıfırlandı: assignment_id=%s status=%s",
                    assignment_id,
                    assignment.status,
                )
                return

            for index, pair_key in enumerate(sorted(pair_keys), start=1):
                await session.refresh(assignment)
                if assignment.status != "analyzing":
                    _log.info(
                        "Analiz iptal edildi/sıfırlandı: assignment_id=%s status=%s (%d/%d öncesi)",
                        assignment_id,
                        assignment.status,
                        index,
                        total,
                    )
                    return

                submission_a = submission_map[pair_key[0]]
                submission_b = submission_map[pair_key[1]]
                spans = find_matching_spans(submission_a.extracted_text, submission_b.extracted_text)
                semantic_result = semantic_results.get(pair_key)
                if semantic_result is not None:
                    spans = (spans + semantic_result.spans)[:70]

                minhash_score = minhash_scores.get(pair_key)
                embedding_score = semantic_result.score if semantic_result is not None else None
                pair = SimilarityPair(
                    id=str(uuid4()),
                    assignment_id=assignment_id,
                    submission_a_id=submission_a.id,
                    submission_b_id=submission_b.id,
                    minhash_score=minhash_score,
                    embedding_score=embedding_score,
                    matched_spans=json.dumps(spans, ensure_ascii=False),
                    reviewed=False,
                    flagged=(minhash_score or 0) >= minhash_threshold
                    or (embedding_score or 0) >= llm_trigger_embedding,
                )

                if _should_call_llm(
                    can_llm and not llm_disabled_by_rate_limit,
                    minhash_score,
                    embedding_score,
                    llm_trigger_minhash,
                    llm_trigger_embedding,
                ):
                    _log.info(
                        "LLM: çift %d/%d (öğr. A=%s, B=%s) mh=%s emb=%s",
                        index,
                        total,
                        submission_map[pair_key[0]].student_name,
                        submission_map[pair_key[1]].student_name,
                        f"{minhash_score:.3f}" if minhash_score is not None else "-",
                        f"{embedding_score:.3f}" if embedding_score is not None else "-",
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
                        _log.warning(
                            "OpenRouter rate limiti devam ediyor; bu analizde kalan LLM "
                            "çağrıları atlanacak, çiftler MinHash/embedding ile kaydedilecek.",
                            exc_info=True,
                        )
                    except Exception:
                        _log.warning("LLM çağrısı başarısız (çift yine de kaydedilir).", exc_info=True)
                    finally:
                        last_llm_finished_at = time.perf_counter()

                session.add(pair)
                new_p = min(0.95, 0.1 + 0.85 * (index / total))
                assignment.progress = new_p
                await session.commit()
                publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
                if index in (1, total) or (total > 1 and index % _progress_log_step == 0):
                    _log.info("İlerleme: %d/%d adım, progress=%.0f%%", index, total, new_p * 100)

            assignment.status = "completed"
            assignment.progress = 1.0
            assignment.analyzed_at = datetime.now(timezone.utc)
            await session.commit()
            publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
            _log.info("Analiz bitti: assignment_id=%s", assignment_id)
        except Exception:
            _log.exception("Analiz başarısız: assignment_id=%s", assignment_id)
            assignment.status = "failed"
            assignment.progress = 0.0
            await session.commit()
            publish_assignment_event(assignment_id, _assignment_status_payload(assignment))
            raise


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
    return {row.key: json.loads(row.value) for row in rows}


async def _compute_semantic_results(
    session,
    submissions: list[Submission],
    threshold: float,
    model_name: str,
):
    await session.execute(
        delete(EmbeddingChunk).where(
            EmbeddingChunk.submission_id.in_([submission.id for submission in submissions])
        )
    )
    cache_dir = str(get_config().models_dir)
    _log.info(
        "Embedding modeli: %s (ilk cümle vektöründe ağır yükleme/indirme; sentence_transformers logu üstte görünür).",
        model_name,
    )
    model = get_local_embedding_model(model_name, cache_dir)
    chunks_by_submission = {submission.id: split_sentences(submission.extracted_text) for submission in submissions}
    for sub in submissions:
        n = len(chunks_by_submission[sub.id])
        _log.info("  + %s: %d cümle (>=5 kelime)", sub.student_name or sub.filename, n)
    vectors_by_submission = {}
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
            session.add(
                EmbeddingChunk(
                    submission_id=submission.id,
                    sentence_index=chunk.sentence_index,
                    sentence_text=chunk.text,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    embedding=serialize_vector(vector),
                )
            )
    await session.commit()
    n_pairs_oe = max(1, len(submissions) * (len(submissions) - 1) // 2)
    _log.info("Anlamsal cosines: %d gönderi çifti karşılaştırılıyor (embedding benzerliği)…", n_pairs_oe)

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


def _should_call_llm(
    can_llm: bool,
    minhash_score: float | None,
    embedding_score: float | None,
    minhash_threshold: float,
    embedding_threshold: float,
) -> bool:
    if not can_llm:
        return False
    return (minhash_score or 0) >= minhash_threshold or (embedding_score or 0) >= embedding_threshold


def _bounded_float(value, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(0.0, min(1.0, parsed))


def _context_text(text: str, spans: list[dict], side: str, radius: int = 200, max_chars: int = 3000) -> str:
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
