from backend.eval.metrics import pair_metrics


def test_pair_metrics_normalizes_pair_order() -> None:
    metrics = pair_metrics(
        predicted={("b", "a"), ("c", "d")},
        truth={("a", "b"), ("e", "f")},
    )

    assert metrics.true_positive == 1
    assert metrics.false_positive == 1
    assert metrics.false_negative == 1
    assert metrics.precision == 0.5
    assert metrics.recall == 0.5
    assert metrics.f1 == 0.5
