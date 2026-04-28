from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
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
        prepared = [_prepare_text(self.model_name, text) for text in texts]
        cached = self._read_cached_vectors(prepared)
        missing = [index for index, vector in enumerate(cached) if vector is None]

        if missing:
            model = self._load_model()
            vectors = model.encode(
                [prepared[index] for index in missing],
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            for index, vector in zip(missing, np.asarray(vectors, dtype=np.float32), strict=True):
                cached[index] = vector
                self._write_cached_vector(prepared[index], vector)

        return np.asarray(cached, dtype=np.float32)

    def _read_cached_vectors(self, prepared_texts: list[str]) -> list[np.ndarray | None]:
        return [self._read_cached_vector(text) for text in prepared_texts]

    def _read_cached_vector(self, prepared_text: str) -> np.ndarray | None:
        path = self._cache_path(prepared_text)
        if path is None or not path.exists():
            return None
        try:
            return np.load(path, allow_pickle=False).astype(np.float32)
        except Exception:
            _log.warning("Embedding cache okunamadı, yeniden üretilecek: %s", path, exc_info=True)
            return None

    def _write_cached_vector(self, prepared_text: str, vector: np.ndarray) -> None:
        path = self._cache_path(prepared_text)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.save(path, np.asarray(vector, dtype=np.float32), allow_pickle=False)
        except Exception:
            _log.warning("Embedding cache yazılamadı: %s", path, exc_info=True)

    def _cache_path(self, prepared_text: str) -> Path | None:
        if not self.cache_dir:
            return None
        digest = sha256(f"{self.model_name}\0{prepared_text}".encode("utf-8")).hexdigest()
        return Path(self.cache_dir) / "embeddings" / f"{digest}.npy"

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
