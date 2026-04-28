from backend.core.scoring import hybrid_similarity_score, risk_band


def test_hybrid_similarity_score_weights_available_signals() -> None:
    score = hybrid_similarity_score(
        minhash_score=0.5,
        embedding_score=0.8,
        tfidf_score=0.7,
        chunk_overlap_score=0.5,
        max_section_semantic=0.6,
        max_section_ngram=0.4,
    )

    assert round(score, 3) == 0.65


def test_hybrid_similarity_score_missing_signals_count_as_zero() -> None:
    assert hybrid_similarity_score(embedding_score=1.0) == 0.3


def test_hybrid_similarity_score_prefers_document_semantic_signal() -> None:
    assert hybrid_similarity_score(document_semantic_score=1.0, embedding_score=0.0) == 0.3


def test_risk_band_thresholds() -> None:
    assert risk_band(0.39) == "low"
    assert risk_band(0.40) == "medium"
    assert risk_band(0.65) == "high"
