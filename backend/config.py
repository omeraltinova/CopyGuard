from __future__ import annotations

import json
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
    },
    "embedding": {
        "mode": "local",
        "local_model": "intfloat/multilingual-e5-large",
    },
    "thresholds": {
        "minhash_jaccard": 0.3,
        "embedding_cosine": 0.85,
        "llm_trigger_minhash": 0.3,
        "llm_trigger_embedding": 0.7,
    },
}


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="KOPYA_TESPIT_", env_file=".env", extra="ignore")

    app_dir: Path = Path.home() / ".kopya-tespit"
    openrouter_api_key: str | None = None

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


@lru_cache
def get_config() -> AppConfig:
    return AppConfig()
