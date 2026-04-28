import numpy as np

from backend.ai.embeddings import LocalEmbeddingModel, deserialize_vector, serialize_vector, split_sentences


class FakeSentenceTransformer:
    def __init__(self) -> None:
        self.calls = 0

    def encode(self, texts, **kwargs):
        self.calls += 1
        return [[float(len(text)), 1.0] for text in texts]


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


def test_local_embedding_model_uses_disk_cache(tmp_path, monkeypatch) -> None:
    fake = FakeSentenceTransformer()
    model = LocalEmbeddingModel("test-model", cache_dir=str(tmp_path))
    monkeypatch.setattr(model, "_load_model", lambda: fake)

    first = model.encode(["aynı metin"])
    second = model.encode(["aynı metin"])

    assert fake.calls == 1
    assert first.tolist() == second.tolist()
