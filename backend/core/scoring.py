from __future__ import annotations

from typing import Literal

RiskBand = Literal["low", "medium", "high"]

DEFAULT_WEIGHTS = {
    "semantic": 0.30,
    "tfidf": 0.25,
    "chunk": 0.25,
    "minhash": 0.10,
    "section": 0.10,
}


def scoring_weights_from_settings(settings: dict | None) -> dict[str, float]:
    values = settings or {}
    return {
        "semantic": _float_setting(values.get("semantic_weight"), DEFAULT_WEIGHTS["semantic"]),
        "tfidf": _float_setting(values.get("tfidf_weight"), DEFAULT_WEIGHTS["tfidf"]),
        "chunk": _float_setting(values.get("chunk_weight"), DEFAULT_WEIGHTS["chunk"]),
        "minhash": _float_setting(values.get("minhash_weight"), DEFAULT_WEIGHTS["minhash"]),
        "section": _float_setting(values.get("section_weight"), DEFAULT_WEIGHTS["section"]),
    }


def hybrid_similarity_score(
    *,
    minhash_score: float | None = None,
    document_semantic_score: float | None = None,
    embedding_score: float | None = None,
    tfidf_score: float | None = None,
    chunk_overlap_score: float | None = None,
    max_section_semantic: float | None = None,
    max_section_ngram: float | None = None,
    weights: dict[str, float] | None = None,
) -> float:
    weights = weights or DEFAULT_WEIGHTS
    total_weight = sum(max(0.0, value) for value in weights.values()) or 1.0
    semantic_score = document_semantic_score if document_semantic_score is not None else embedding_score
    section_score = max(max_section_semantic or 0.0, max_section_ngram or 0.0)
    score = (
        weights.get("semantic", 0.0) * (semantic_score or 0.0)
        + weights.get("tfidf", 0.0) * (tfidf_score or 0.0)
        + weights.get("chunk", 0.0) * (chunk_overlap_score or 0.0)
        + weights.get("minhash", 0.0) * (minhash_score or 0.0)
        + weights.get("section", 0.0) * section_score
    ) / total_weight
    return min(1.0, max(0.0, score))


def risk_band(score: float, *, low_threshold: float = 0.40, high_threshold: float = 0.65) -> RiskBand:
    if score >= high_threshold:
        return "high"
    if score >= low_threshold:
        return "medium"
    return "low"


def _float_setting(value, default: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        parsed = default
    return max(0.0, min(1.0, parsed))
