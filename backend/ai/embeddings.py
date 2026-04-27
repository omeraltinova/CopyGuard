from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
import re

import numpy as np

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class SentenceChunk:
    sentence_index: int
    text: str
    char_start: int
    char_end: int


def split_sentences(text: str, min_words: int = 5) -> list[SentenceChunk]:
    chunks: list[SentenceChunk] = []
    start = 0
    sentence_index = 0

    for match in re.finditer(r"[^.!?\n]+(?:[.!?]+|\n|$)", text, flags=re.UNICODE):
        raw = match.group(0)
        cleaned = " ".join(raw.split())
        if len(cleaned.split()) >= min_words:
            chunks.append(
                SentenceChunk(
                    sentence_index=sentence_index,
                    text=cleaned,
                    char_start=match.start(),
                    char_end=match.end(),
                )
            )
            sentence_index += 1
        start = match.end()

    tail = text[start:].strip()
    if tail and len(tail.split()) >= min_words:
        chunks.append(
            SentenceChunk(
                sentence_index=sentence_index,
                text=" ".join(tail.split()),
                char_start=start,
                char_end=len(text),
            )
        )

    return chunks


class LocalEmbeddingModel:
    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model = None

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        model = self._load_model()
        prepared = [_prepare_text(self.model_name, text) for text in texts]
        vectors = model.encode(
            prepared,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)

    def _load_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            _log.info(
                "Embedding modeli diske/önbelleğe yükleniyor: %s (cache: %s). "
                "İlk seferde HuggingFace’ten indirme CPU’ya göre birkaç dakika sürebilir; ilerleme burada takılabilir gibi görünebilir.",
                self.model_name,
                self.cache_dir,
            )
            t0 = time.perf_counter()
            self._model = SentenceTransformer(self.model_name, cache_folder=self.cache_dir)
            _log.info("Embedding modeli bellekte hazır (%.1f s).", time.perf_counter() - t0)
        return self._model


@lru_cache(maxsize=4)
def get_local_embedding_model(model_name: str, cache_dir: str | None = None) -> LocalEmbeddingModel:
    return LocalEmbeddingModel(model_name=model_name, cache_dir=cache_dir)


def serialize_vector(vector: np.ndarray) -> bytes:
    buffer = BytesIO()
    np.save(buffer, np.asarray(vector, dtype=np.float32), allow_pickle=False)
    return buffer.getvalue()


def deserialize_vector(data: bytes) -> np.ndarray:
    return np.load(BytesIO(data), allow_pickle=False).astype(np.float32)


def _prepare_text(model_name: str, text: str) -> str:
    if "multilingual-e5" in model_name.lower() and not text.startswith(("query: ", "passage: ")):
        return f"passage: {text}"
    return text
