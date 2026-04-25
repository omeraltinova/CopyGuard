from backend.core.normalize import normalize_text


def test_turkish_uppercase_normalization() -> None:
    assert normalize_text("İSTANBUL") == "istanbul"
    assert normalize_text("IRAK") == "ırak"


def test_turkish_characters_are_preserved() -> None:
    assert normalize_text("Ğ Ü Ş I İ Ö Ç") == "ğ ü ş ı i ö ç"


def test_unicode_nfc_normalization() -> None:
    composed = "é"
    decomposed = "e\u0301"
    assert normalize_text(composed) == normalize_text(decomposed)


def test_apostrophe_and_numbers_are_cleaned() -> None:
    assert normalize_text("Türkiye'de 2024'te") == "türkiye de 2024 te"


def test_whitespace_is_collapsed() -> None:
    assert normalize_text("  Merhaba,\n\t dünya!  ") == "merhaba dünya"
