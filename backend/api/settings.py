from __future__ import annotations

import json
from copy import deepcopy

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.schemas import SettingsUpdate
from backend.api.serializers import serialize_settings
from backend.config import DEFAULT_SETTINGS
from backend.db.models import Setting
from backend.db.session import get_session

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
async def get_settings(session: AsyncSession = Depends(get_session)) -> dict:
    rows = (await session.scalars(select(Setting))).all()
    settings = serialize_settings(list(rows))
    return _mask_keys(settings)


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
            settings[key] = {**settings.get(key, {}), **value}

    for key, value in settings.items():
        row = await session.get(Setting, key)
        if row is None:
            session.add(Setting(key=key, value=json.dumps(value, ensure_ascii=False)))
        else:
            row.value = json.dumps(value, ensure_ascii=False)

    await session.commit()
    return _mask_keys(settings)


@router.post("/test-llm")
async def test_llm() -> dict:
    return {"ok": True, "message": "LLM test endpoint'i hazır. Gerçek sağlayıcı çağrısı Faz 4 genişletmesinde yapılacak."}


@router.post("/test-embedding")
async def test_embedding() -> dict:
    return {"ok": True, "message": "Embedding test endpoint'i hazır. Gerçek embedding çağrısı Faz 4 genişletmesinde yapılacak."}


def _mask_keys(settings: dict) -> dict:
    masked = deepcopy(settings)
    for section in ("llm", "embedding"):
        api_key = masked.get(section, {}).get("api_key")
        if api_key:
            masked[section]["api_key"] = f"{api_key[:4]}...{api_key[-4:]}" if len(api_key) > 8 else "****"
    return masked
