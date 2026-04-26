import numpy as np

from backend.ai.embeddings import SentenceChunk
from backend.ai.semantic_match import find_semantic_matches


def test_find_semantic_matches_returns_high_similarity_spans() -> None:
    chunks_a = [SentenceChunk(0, "a", 0, 10), SentenceChunk(1, "b", 11, 20)]
    chunks_b = [SentenceChunk(0, "x", 3, 13), SentenceChunk(1, "y", 14, 24)]
    vectors_a = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
    vectors_b = np.array([[1.0, 0.0], [0.5, 0.5]], dtype=np.float32)

    result = find_semantic_matches(chunks_a, vectors_a, chunks_b, vectors_b, threshold=0.9)

    assert result.score == 1.0
    assert result.strong_match_count == 1
    assert result.spans == [
        {
            "a_start": 0,
            "a_end": 10,
            "b_start": 3,
            "b_end": 13,
            "kind": "semantic",
            "score": 1.0,
        }
    ]
