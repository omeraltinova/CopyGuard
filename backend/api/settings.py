from __future__ import annotations

import json
from copy import deepcopy
from asyncio import to_thread

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.embeddings import get_local_embedding_model
from backend.ai.llm_client import OpenRouterClient, llm_config_from_settings, models_url
from backend.api.schemas import SettingsUpdate
from backend.api.serializers import serialize_settings
from backend.config import (
    DEFAULT_SETTINGS,
    get_config,
    resolve_settings_effective,
    strip_incoming_respecting_env_locks,
)
from backend.db.models import Setting
from backend.db.session import get_session

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings(session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.scalars(select(Setting))).all()
    raw = serialize_settings(list(rows)) or {}
    return _with_secret_status(resolve_settings_effective(raw))


@router.put("")
async def update_settings(
    payload: SettingsUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    current_rows = (await session.scalars(select(Setting))).all()
    settings = serialize_settings(list(current_rows)) or deepcopy(DEFAULT_SETTINGS)

    for key in ("llm", "embedding", "thresholds", "scoring", "clustering"):
        value = getattr(payload, key)
        if value is not None:
            if key == "llm":
                value = {field: field_value for field, field_value in value.items() if field != "api_key"}
            value = strip_incoming_respecting_env_locks(key, value)
            if value is None:
                continue
            merged = {**settings.get(key, {}), **value}
            if key == "llm":
                merged["api_key"] = None
            settings[key] = merged

    for key, value in settings.items():
        row = await session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=json.dumps(value, ensure_ascii=False)))
        else:
            row.value = json.dumps(value, ensure_ascii=False)

    await session.commit()
    raw = serialize_settings((await session.scalars(select(Setting))).all()) or {}
    return _with_secret_status(resolve_settings_effective(raw))


@router.post("/test-llm")
async def test_llm(session: AsyncSession = Depends(get_session)) -> dict:
    raw = serialize_settings((await session.scalars(select(Setting))).all()) or {}
    config = llm_config_from_settings(raw)
    if not config.api_key:
        raise HTTPException(
            status_code=400,
            detail={"error": "LLM API key girilmemiş.", "code": "missing_llm_api_key"},
        )
    try:
        content = await OpenRouterClient(config).chat_json(
            [
                {
                    "role": "system",
                    "content": "Yanıtını sadece geçerli JSON olarak ver.",
                },
                {
                    "role": "user",
                    "content": '{"mesaj":"CopyGuard LLM bağlantı testi başarılı mı?"}',
                },
            ]
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "LLM bağlantı testi başarısız.", "code": "llm_test_failed"},
        ) from exc
    return {"ok": True, "message": "LLM bağlantısı çalışıyor.", "raw": content}


@router.get("/models")
async def list_llm_models(
    api_base: str | None = Query(default=None),
    provider: str | None = Query(default=None),
    session: AsyncSession = Depends(get_session),
) -> dict:
    raw = serialize_settings((await session.scalars(select(Setting))).all()) or {}
    if api_base or provider:
        raw = deepcopy(raw)
        llm = raw.setdefault("llm", {})
        if api_base:
            llm["api_base"] = api_base
        if provider:
            llm["provider"] = provider
    config = llm_config_from_settings(raw)
    try:
        models = await OpenRouterClient(config, timeout=20.0).list_models()
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "Model listesi alınamadı.", "code": "llm_models_failed"},
        ) from exc
    return {"ok": True, "models_url": models_url(config.api_base, config.provider), "models": models}


@router.post("/test-embedding")
async def test_embedding(session: AsyncSession = Depends(get_session)) -> dict:
    raw = serialize_settings((await session.scalars(select(Setting))).all()) or {}
    model_name = resolve_settings_effective(raw)["embedding"]["local_model"]
    model = get_local_embedding_model(model_name, str(get_config().models_dir))
    try:
        vectors = await to_thread(model.encode, ["Bu kısa cümle embedding bağlantısını test eder."])
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "Embedding modeli yüklenemedi.", "code": "embedding_test_failed"},
        ) from exc
    vector = vectors[0]
    return {
        "ok": True,
        "message": "Embedding modeli çalışıyor.",
        "model": model_name,
        "dimension": int(vector.shape[0]),
    }


def _with_secret_status(effective: dict) -> dict:
    masked = deepcopy(effective)
    cfg = get_config()
    masked.setdefault("llm", {})["api_key"] = None
    llm = masked.setdefault("llm", {})
    emb = masked.setdefault("embedding", {})
    llm["api_key_source"] = "env" if cfg.llm_api_key or cfg.openrouter_api_key else "missing"
    llm["model_source"] = "env" if cfg.llm_model is not None else "database"
    llm["api_base_source"] = "env" if cfg.llm_api_base is not None else "database"
    llm["max_tokens_source"] = "env" if cfg.llm_max_tokens is not None else "database"
    llm["temperature_source"] = "env" if cfg.llm_temperature is not None else "database"
    llm["full_ai_max_chars_per_submission_source"] = (
        "env" if cfg.llm_full_ai_max_chars_per_submission is not None else "database"
    )
    emb["local_model_source"] = "env" if cfg.embedding_local_model is not None else "database"
    return masked
