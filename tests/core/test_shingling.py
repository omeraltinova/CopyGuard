import pytest

from backend.core.shingling import word_shingles


def test_word_shingles_uses_five_word_windows_by_default() -> None:
    result = word_shingles("bir iki üç dört beş altı")
    assert result == {"bir iki üç dört beş", "iki üç dört beş altı"}


def test_word_shingles_falls_back_for_short_text() -> None:
    assert word_shingles("bir iki üç") == {"bir iki üç"}


def test_word_shingles_returns_empty_set_for_empty_text() -> None:
    assert word_shingles("") == set()


def test_word_shingles_rejects_invalid_k() -> None:
    with pytest.raises(ValueError):
        word_shingles("metin", k=0)
