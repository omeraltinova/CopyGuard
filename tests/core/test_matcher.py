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
