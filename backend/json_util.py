from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

_log = logging.getLogger(__name__)

T = TypeVar("T")


def json_loads_default(raw: str | None, default: T) -> T:
    """Parse JSON from DB/UI strings; on failure return ``default`` instead of raising."""
    if raw is None:
        return default
    text = raw.strip()
    if not text:
        return default
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError, ValueError):
        _log.warning("Stored JSON parse failed; using default.")
        return default


def json_loads_dict_default(raw: str | None, default: dict[str, Any]) -> dict[str, Any]:
    parsed = json_loads_default(raw, default)
    if isinstance(parsed, dict):
        return parsed
    _log.warning("Stored JSON was not an object; using default.")
    return dict(default)


def json_loads_list_default(raw: str | None, default: list[Any]) -> list[Any]:
    parsed = json_loads_default(raw, default)
    if isinstance(parsed, list):
        return parsed
    _log.warning("Stored JSON was not an array; using default.")
    return list(default)
