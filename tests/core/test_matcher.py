from backend.core.matcher import find_matching_spans


def test_find_matching_spans_returns_raw_offsets() -> None:
    text_a = "Giriş. Bu bölüm algoritma analizi için temel kavramları açıklar. Sonuç."
    text_b = "Özet. Bu bölüm algoritma analizi için temel kavramları anlatır."

    spans = find_matching_spans(text_a, text_b, k=5)

    assert spans
    first = spans[0]
    assert text_a[first["a_start"] : first["a_end"]].startswith("Bu bölüm algoritma")
    assert text_b[first["b_start"] : first["b_end"]].startswith("Bu bölüm algoritma")
    assert first["kind"] == "exact"


def test_find_matching_spans_merges_overlapping_exact_windows() -> None:
    shared = "Bu bölüm algoritma analizi için temel kavramları ve örnekleri açıklar"
    text_a = f"Giriş. {shared}. Sonuç."
    text_b = f"Özet. {shared}. Kapanış."

    spans = find_matching_spans(text_a, text_b, k=5)

    assert len(spans) == 1
    span = spans[0]
    assert text_a[span["a_start"] : span["a_end"]] == shared
    assert text_b[span["b_start"] : span["b_end"]] == shared
