import numpy as np

from backend.core.topics import cluster_topics


def test_cluster_topics_assigns_keywords_per_cluster() -> None:
    ids = ["a", "b", "c", "d"]
    texts = [
        "yapay zeka makine öğrenmesi model algoritma",
        "derin öğrenme yapay zeka sinir ağı model",
        "iklim değişikliği karbon emisyon enerji",
        "küresel ısınma iklim karbon salımı",
    ]
    embeddings = np.asarray(
        [
            [1.0, 0.0],
            [0.9, 0.1],
            [0.0, 1.0],
            [0.1, 0.9],
        ],
        dtype=np.float32,
    )

    result = cluster_topics(ids, texts, embeddings, max_k=3, top_terms=3)

    assert set(result) == set(ids)
    assert result["a"].cluster == result["b"].cluster
    assert result["c"].cluster == result["d"].cluster
    assert result["a"].cluster != result["c"].cluster
    assert result["a"].keywords
    assert result["c"].keywords


def test_cluster_topics_small_batches_use_single_cluster() -> None:
    result = cluster_topics(
        ["a", "b"],
        ["bir metin", "ikinci metin"],
        np.asarray([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
    )

    assert {topic.cluster for topic in result.values()} == {0}
