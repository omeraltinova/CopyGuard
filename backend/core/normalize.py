from __future__ import annotations

import re
import unicodedata

TURKISH_TRANSLATION = str.maketrans({"İ": "i", "I": "ı"})


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.translate(TURKISH_TRANSLATION).lower().casefold()
    normalized = re.sub(r"[^\w\s]", " ", normalized, flags=re.UNICODE)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized
