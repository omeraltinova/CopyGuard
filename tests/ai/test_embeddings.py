import numpy as np

from backend.ai.embeddings import deserialize_vector, serialize_vector, split_sentences


def test_split_sentences_keeps_offsets() -> None:
    text = "Kisa. Bu cumle yeterince uzun oldugu icin secilir. Bu da bes kelimeden uzundur!"

    chunks = split_sentences(text)

    assert len(chunks) == 2
    assert chunks[0].text.startswith("Bu cumle")
    assert text[chunks[0].char_start : chunks[0].char_end].strip().startswith("Bu cumle")


def test_vector_roundtrip() -> None:
    vector = np.array([0.1, 0.2, 0.3], dtype=np.float32)

    restored = deserialize_vector(serialize_vector(vector))

    np.testing.assert_allclose(restored, vector)
