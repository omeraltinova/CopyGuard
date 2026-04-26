from __future__ import annotations

import json
from copy import deepcopy
from asyncio import to_thread

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.ai.embeddings import get_local_embedding_model
from backend.ai.llm_client import OpenRouterClient, llm_config_from_settings
from backend.api.schemas import SettingsUpdate
from backend.api.serializers import serialize_settings
from backend.config import DEFAULT_SETTINGS, get_config
from backend.db.models import Setting
from backend.db.session import get_session

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings(session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.scalars(select(Setting))).all()
    settings = serialize_settings(list(rows))
    return _with_secret_status(settings)


@router.put("")
async def update_settings(
    payload: SettingsUpdate,
    session: AsyncSession = Depends(get_session),
) -> dict:
    current_rows = (await session.scalars(select(Setting))).all()
    settings = serialize_settings(list(current_rows)) or deepcopy(DEFAULT_SETTINGS)

    for key in ("llm", "embedding", "thresholds"):
        value = getattr(payload, key)
        if value is not None:
            if key == "llm":
                value = {field: field_value for field, field_value in value.items() if field != "api_key"}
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
    return _with_secret_status(settings)


@router.post("/test-llm")
async def test_llm(session: AsyncSession = Depends(get_session)) -> dict:
    settings = serialize_settings((await session.scalars(select(Setting))).all())
    config = llm_config_from_settings(settings)
    if not config.api_key:
        raise HTTPException(
            status_code=400,
            detail={"error": "OpenRouter API key girilmemiş.", "code": "missing_llm_api_key"},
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
                    "content": '{"mesaj":"Kopya Tespit LLM bağlantı testi başarılı mı?"}',
                },
            ]
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "OpenRouter bağlantı testi başarısız.", "code": "llm_test_failed"},
        ) from exc
    return {"ok": True, "message": "LLM bağlantısı çalışıyor.", "raw": content}


@router.post("/test-embedding")
async def test_embedding(session: AsyncSession = Depends(get_session)) -> dict:
    settings = serialize_settings((await session.scalars(select(Setting))).all())
    model_name = settings.get("embedding", {}).get("local_model") or DEFAULT_SETTINGS["embedding"]["local_model"]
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


def _with_secret_status(settings: dict) -> dict:
    masked = deepcopy(settings)
    masked.setdefault("llm", {})["api_key"] = None
    masked["llm"]["api_key_source"] = "env" if get_config().openrouter_api_key else "missing"
    return masked
