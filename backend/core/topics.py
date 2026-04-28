from __future__ import annotations

from dataclasses import dataclass
from math import sqrt

import numpy as np


@dataclass(frozen=True)
class TopicAssignment:
    cluster: int
    keywords: list[str]


def cluster_topics(
    ids: list[str],
    texts: list[str],
    embeddings: np.ndarray,
    *,
    max_k: int = 10,
    top_terms: int = 6,
) -> dict[str, TopicAssignment]:
    if not ids:
        return {}
    if len(ids) != len(texts) or len(ids) != len(embeddings):
        raise ValueError("ids, texts ve embeddings aynı uzunlukta olmalı.")

    labels = _cluster_labels(embeddings, max_k=max_k)
    keywords_by_cluster = _cluster_keywords(texts, labels, top_terms=top_terms)
    return {
        doc_id: TopicAssignment(
            cluster=int(label),
            keywords=keywords_by_cluster.get(int(label), []),
        )
        for doc_id, label in zip(ids, labels, strict=True)
    }


def _cluster_labels(embeddings: np.ndarray, *, max_k: int) -> np.ndarray:
    from sklearn.cluster import AgglomerativeClustering
    from sklearn.metrics import silhouette_score

    n_docs = len(embeddings)
    if n_docs < 3:
        return np.zeros(n_docs, dtype=int)

    normalized = _normalize_rows(embeddings)
    best_labels: np.ndarray | None = None
    best_score = float("-inf")
    upper_k = min(max_k, n_docs - 1, max(2, round(sqrt(n_docs)) + 2))

    for k in range(2, upper_k + 1):
        labels = AgglomerativeClustering(
            n_clusters=k,
            metric="cosine",
            linkage="average",
        ).fit_predict(normalized)
        if len(set(labels)) < 2:
            continue
        score = silhouette_score(normalized, labels, metric="cosine")
        if score > best_score:
            best_score = float(score)
            best_labels = labels.astype(int)

    return best_labels if best_labels is not None else np.zeros(n_docs, dtype=int)


def _cluster_keywords(texts: list[str], labels: np.ndarray, *, top_terms: int) -> dict[int, list[str]]:
    from sklearn.feature_extraction.text import TfidfVectorizer

    clusters = sorted({int(label) for label in labels})
    cluster_texts = ["\n".join(text for text, label in zip(texts, labels) if int(label) == cluster) for cluster in clusters]
    try:
        vectorizer = TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 2),
            min_df=1,
            max_df=0.95,
            sublinear_tf=True,
            max_features=3000,
        )
        matrix = vectorizer.fit_transform(cluster_texts)
    except ValueError:
        return {cluster: [] for cluster in clusters}

    terms = np.asarray(vectorizer.get_feature_names_out())
    result: dict[int, list[str]] = {}
    for row_index, cluster in enumerate(clusters):
        row = matrix.getrow(row_index)
        if row.nnz == 0:
            result[cluster] = []
            continue
        top_indices = row.toarray().ravel().argsort()[::-1][:top_terms]
        result[cluster] = [str(terms[index]) for index in top_indices if row[0, index] > 0]
    return result


def _normalize_rows(matrix: np.ndarray) -> np.ndarray:
    values = np.asarray(matrix, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return values / norms
