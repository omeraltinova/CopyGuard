from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from backend.ai.embeddings import SentenceChunk


@dataclass(frozen=True)
class SemanticMatchResult:
    score: float
    spans: list[dict[str, int | str | float]]
    strong_match_count: int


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
    spans: list[dict[str, int | str | float]] = []
    used_a: set[int] = set()
    used_b: set[int] = set()
    for score, a_index, b_index in candidates:
        if a_index in used_a or b_index in used_b:
            continue
        used_a.add(a_index)
        used_b.add(b_index)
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
        if len(spans) >= max_spans:
            break

    return SemanticMatchResult(
        score=float(matrix.max()),
        spans=spans,
        strong_match_count=len(candidates),
    )


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    values = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return values / norms
