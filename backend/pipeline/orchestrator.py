from __future__ import annotations

import json
from asyncio import to_thread
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import delete, select

from backend.ai.embeddings import (
    get_local_embedding_model,
    serialize_vector,
    split_sentences,
)
from backend.ai.llm_client import llm_config_from_settings
from backend.ai.llm_judge import judge_pair
from backend.ai.semantic_match import find_semantic_matches
from backend.config import get_config
from backend.core.matcher import find_matching_spans
from backend.core.minhash import deserialize_minhash, find_candidate_pairs
from backend.db.models import Assignment, EmbeddingChunk, Setting, SimilarityPair, Submission
from backend.db.session import get_session_factory


async def run_analysis(assignment_id: str) -> None:
    session_factory = get_session_factory()
    async with session_factory() as session:
        assignment = await session.get(Assignment, assignment_id)
        if assignment is None:
            return

        assignment.status = "analyzing"
        assignment.progress = 0.05
        await session.commit()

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
                assignment.status = "completed"
                assignment.progress = 1.0
                assignment.analyzed_at = datetime.now(timezone.utc)
                await session.commit()
                return

            candidates = find_candidate_pairs(
                signatures,
                lsh_threshold=0.2,
                pair_threshold=0.2,
            )
            minhash_scores = {
                _pair_key(candidate.submission_a, candidate.submission_b): candidate.score
                for candidate in candidates
            }

            settings = await _load_settings(session)
            thresholds = settings.get("thresholds", {})
            embedding_threshold = float(thresholds.get("embedding_cosine", 0.85))
            llm_trigger_minhash = float(thresholds.get("llm_trigger_minhash", 0.3))
            llm_trigger_embedding = float(thresholds.get("llm_trigger_embedding", 0.7))

            semantic_results = {}
            try:
                semantic_results = await _compute_semantic_results(
                    session=session,
                    submissions=submissions,
                    threshold=embedding_threshold,
                    model_name=settings.get("embedding", {}).get(
                        "local_model",
                        "intfloat/multilingual-e5-large",
                    ),
                )
            except Exception:
                await session.rollback()
                semantic_results = {}

            pair_keys = set(minhash_scores) | {
                key
                for key, result in semantic_results.items()
                if result.score >= llm_trigger_embedding or result.strong_match_count >= 3
            }
            total = max(len(pair_keys), 1)

            for index, pair_key in enumerate(sorted(pair_keys), start=1):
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
                    flagged=(minhash_score or 0) >= 0.3 or (embedding_score or 0) >= embedding_threshold,
                )

                if _should_call_llm(
                    settings,
                    minhash_score,
                    embedding_score,
                    llm_trigger_minhash,
                    llm_trigger_embedding,
                ):
                    try:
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
                            config=llm_config_from_settings(settings),
                        )
                        pair.llm_category = llm_result.category
                        pair.llm_confidence = llm_result.confidence
                        pair.llm_explanation = llm_result.explanation
                    except Exception:
                        pass

                session.add(pair)
                assignment.progress = min(0.95, 0.1 + 0.85 * (index / total))
                await session.commit()

            assignment.status = "completed"
            assignment.progress = 1.0
            assignment.analyzed_at = datetime.now(timezone.utc)
            await session.commit()
        except Exception:
            assignment.status = "failed"
            assignment.progress = 0.0
            await session.commit()
            raise


def _pair_key(left: str, right: str) -> tuple[str, str]:
    first, second = sorted((left, right))
    return first, second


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
    model = get_local_embedding_model(model_name, cache_dir)
    chunks_by_submission = {submission.id: split_sentences(submission.extracted_text) for submission in submissions}
    vectors_by_submission = {}

    for submission in submissions:
        chunks = chunks_by_submission[submission.id]
        vectors = await to_thread(model.encode, [chunk.text for chunk in chunks])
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
    settings: dict,
    minhash_score: float | None,
    embedding_score: float | None,
    minhash_threshold: float,
    embedding_threshold: float,
) -> bool:
    if not llm_config_from_settings(settings).api_key:
        return False
    return (minhash_score or 0) >= minhash_threshold or (embedding_score or 0) >= embedding_threshold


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
