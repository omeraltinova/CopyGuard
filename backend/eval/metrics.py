from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PairMetrics:
    true_positive: int
    false_positive: int
    false_negative: int
    precision: float
    recall: float
    f1: float


def pair_metrics(predicted: set[tuple[str, str]], truth: set[tuple[str, str]]) -> PairMetrics:
    normalized_predicted = {_normalize_pair(*pair) for pair in predicted}
    normalized_truth = {_normalize_pair(*pair) for pair in truth}
    tp = len(normalized_predicted & normalized_truth)
    fp = len(normalized_predicted - normalized_truth)
    fn = len(normalized_truth - normalized_predicted)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return PairMetrics(
        true_positive=tp,
        false_positive=fp,
        false_negative=fn,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def _normalize_pair(left: str, right: str) -> tuple[str, str]:
    first, second = sorted((left, right))
    return first, second
