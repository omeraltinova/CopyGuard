from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from backend.ai.embeddings import SentenceChunk


@dataclass(frozen=True)
class SemanticMatchResult:
    score: float
    spans: list[dict[str, int | str | float]]
    strong_match_count: int
    max_score: float = 0.0
    coverage: float = 0.0


def cosine_matrix(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    if left.size == 0 or right.size == 0:
        return np.empty((0, 0), dtype=np.float32)

    left_norm = _normalize_rows(left)
    right_norm = _normalize_rows(right)
    return np.matmul(left_norm, right_norm.T)


def find_semantic_matches(
    chunks_a: list[SentenceChunk],
    vectors_a: np.ndarray,
    chunks_b: list[SentenceChunk],
    vectors_b: np.ndarray,
    threshold: float = 0.85,
    max_spans: int = 20,
) -> SemanticMatchResult:
    matrix = cosine_matrix(vectors_a, vectors_b)
    if matrix.size == 0:
        return SemanticMatchResult(score=0.0, spans=[], strong_match_count=0)

    candidates: list[tuple[float, int, int]] = []
    for a_index, b_index in zip(*np.where(matrix >= threshold), strict=False):
        candidates.append((float(matrix[a_index, b_index]), int(a_index), int(b_index)))

    candidates.sort(reverse=True)
    matches: list[tuple[float, int, int]] = []
    used_a: set[int] = set()
    used_b: set[int] = set()
    for score, a_index, b_index in candidates:
        if a_index in used_a or b_index in used_b:
            continue
        used_a.add(a_index)
        used_b.add(b_index)
        matches.append((score, a_index, b_index))

    spans: list[dict[str, int | str | float]] = []
    for score, a_index, b_index in matches[:max_spans]:
        chunk_a = chunks_a[a_index]
        chunk_b = chunks_b[b_index]
        spans.append(
            {
                "a_start": chunk_a.char_start,
                "a_end": chunk_a.char_end,
                "b_start": chunk_b.char_start,
                "b_end": chunk_b.char_end,
                "kind": "semantic",
                "score": round(score, 4),
            }
        )

    score, coverage = _aggregate_semantic_score(
        matches=matches,
        chunks_a_count=len(chunks_a),
        chunks_b_count=len(chunks_b),
    )

    return SemanticMatchResult(
        score=score,
        spans=spans,
        strong_match_count=len(matches),
        max_score=float(matches[0][0]) if matches else float(matrix.max()),
        coverage=coverage,
    )


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    values = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return values / norms


def _aggregate_semantic_score(
    matches: list[tuple[float, int, int]],
    chunks_a_count: int,
    chunks_b_count: int,
) -> tuple[float, float]:
    if not matches or chunks_a_count == 0 or chunks_b_count == 0:
        return 0.0, 0.0

    used_a = {a_index for _, a_index, _ in matches}
    used_b = {b_index for _, _, b_index in matches}
    coverage = ((len(used_a) / chunks_a_count) + (len(used_b) / chunks_b_count)) / 2
    average_score = float(np.mean([score for score, _, _ in matches]))

    # Keep a small similarity component, but require document coverage for high scores.
    score = average_score * (0.25 + 0.75 * coverage)
    return round(min(1.0, score), 4), round(coverage, 4)
