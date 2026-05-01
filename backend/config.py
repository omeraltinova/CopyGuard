from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SETTINGS: dict[str, Any] = {
    "llm": {
        "provider": "openrouter",
        "model": "anthropic/claude-3.5-haiku",
        "api_key": None,
        "api_base": "https://openrouter.ai/api/v1",
        "max_tokens": 1000,
        "temperature": 0.0,
        "full_ai_max_chars_per_submission": 12000,
        "full_ai_concurrency": 4,
    },
    "embedding": {
        "mode": "local",
        "local_model": "intfloat/multilingual-e5-large",
    },
    "thresholds": {
        "minhash_jaccard": 0.15,
        "embedding_cosine": 0.85,
        "llm_trigger_minhash": 0.15,
        "llm_trigger_embedding": 0.7,
        "section_ngram": 0.25,
        "tfidf_cosine": 0.6,
    },
    "scoring": {
        "semantic_weight": 0.30,
        "tfidf_weight": 0.25,
        "chunk_weight": 0.25,
        "minhash_weight": 0.10,
        "section_weight": 0.10,
        "low_threshold": 0.40,
        "high_threshold": 0.65,
    },
    "clustering": {
        "max_k": 10,
        "top_terms": 8,
    },
}


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KOPYA_TESPIT_", env_file=".env", extra="ignore")

    app_dir: Path = Path.home() / ".kopya-tespit"
    openrouter_api_key: str | None = None
    llm_api_key: str | None = None
    # İsteğe bağlı: .env üzerinden DB/UI ayarlarının üzerine yazılır (kilitlenir)
    llm_model: str | None = None
    llm_api_base: str | None = None
    llm_max_tokens: int | None = None
    llm_temperature: float | None = None
    llm_max_retries: int | None = None
    llm_retry_base_seconds: float | None = None
    llm_retry_max_seconds: float | None = None
    llm_request_delay_seconds: float | None = None
    llm_full_ai_max_chars_per_submission: int | None = None
    llm_full_ai_concurrency: int | None = None
    embedding_local_model: str | None = None

    @property
    def database_path(self) -> Path:
        return self.app_dir / "app.db"

    @property
    def database_url(self) -> str:
        return f"sqlite+aiosqlite:///{self.database_path.as_posix()}"

    @property
    def uploads_dir(self) -> Path:
        return self.app_dir / "uploads"

    @property
    def models_dir(self) -> Path:
        return self.app_dir / "models"

    @property
    def config_path(self) -> Path:
        return self.app_dir / "config.json"

    def ensure_directories(self) -> None:
        self.app_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)

    def ensure_config_file(self) -> None:
        self.ensure_directories()
        if not self.config_path.exists():
            self.config_path.write_text(
                json.dumps(DEFAULT_SETTINGS, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )


def merge_stored_with_defaults(stored: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(DEFAULT_SETTINGS)
    for section in ("llm", "embedding", "thresholds", "scoring", "clustering"):
        if section in stored and isinstance(stored[section], dict):
            out[section] = {**out[section], **stored[section]}  # type: ignore[assignment]
    return out


def apply_env_to_merged(merged: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(merged)
    c = get_config()
    if c.llm_model is not None:
        out.setdefault("llm", {})["model"] = c.llm_model
    if c.llm_api_base is not None:
        out.setdefault("llm", {})["api_base"] = c.llm_api_base
    if c.llm_max_tokens is not None:
        out.setdefault("llm", {})["max_tokens"] = c.llm_max_tokens
    if c.llm_temperature is not None:
        out.setdefault("llm", {})["temperature"] = c.llm_temperature
    if c.llm_full_ai_max_chars_per_submission is not None:
        out.setdefault("llm", {})["full_ai_max_chars_per_submission"] = c.llm_full_ai_max_chars_per_submission
    if c.llm_full_ai_concurrency is not None:
        out.setdefault("llm", {})["full_ai_concurrency"] = c.llm_full_ai_concurrency
    if c.embedding_local_model is not None:
        out.setdefault("embedding", {})["local_model"] = c.embedding_local_model
    return out


def resolve_settings_effective(stored: dict[str, Any]) -> dict[str, Any]:
    return apply_env_to_merged(merge_stored_with_defaults(stored))


def strip_incoming_respecting_env_locks(
    section: str, incoming: dict[str, Any] | None
) -> dict[str, Any] | None:
    if incoming is None or not isinstance(incoming, dict):
        return None
    c = get_config()
    d: dict[str, Any] = {k: v for k, v in incoming.items() if not (section == "llm" and k == "api_key")}
    if section == "llm":
        if c.llm_model is not None:
            d.pop("model", None)
        if c.llm_api_base is not None:
            d.pop("api_base", None)
        if c.llm_max_tokens is not None:
            d.pop("max_tokens", None)
        if c.llm_temperature is not None:
            d.pop("temperature", None)
        if c.llm_full_ai_max_chars_per_submission is not None:
            d.pop("full_ai_max_chars_per_submission", None)
        if c.llm_full_ai_concurrency is not None:
            d.pop("full_ai_concurrency", None)
    elif section == "embedding" and c.embedding_local_model is not None:
        d.pop("local_model", None)
    return d


@lru_cache
def get_config() -> AppConfig:
    return AppConfig()
