from __future__ import annotations

import re
import unicodedata
from collections import Counter
from math import ceil


COVER_KEYWORDS = (
    "hazırlayan",
    "hazirlayan",
    "öğrenci",
    "ogrenci",
    "üniversite",
    "universite",
    "fakülte",
    "fakulte",
    "bölüm",
    "bolum",
    "ders",
    "ödev",
    "odev",
    "prepared by",
    "student",
    "university",
    "department",
    "assignment",
)

BIBLIOGRAPHY_RE = re.compile(
    r"^\s*(?:\d+\s*[\.)]\s*)?(?:kaynak[çc]a|kaynaklar|references|bibliography)\s*[:\-]?$",
    flags=re.IGNORECASE,
)

PAGE_ARTIFACT_RE = re.compile(
    r"^\s*(?:\d+|sayfa\s+\d+(?:\s*/\s*\d+)?|page\s+\d+(?:\s+of\s+\d+)?)\s*$",
    flags=re.IGNORECASE,
)


def clean_extracted_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = repair_hyphenated_line_breaks(text)
    text = strip_page_artifacts(text)
    text = strip_cover_page(text)
    text = strip_bibliography(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def clean_corpus_texts(texts: list[str]) -> list[str]:
    cleaned = [clean_extracted_text(text) for text in texts]
    return remove_common_boilerplate(cleaned)


def remove_common_boilerplate(
    texts: list[str],
    *,
    doc_fraction: float = 0.8,
    min_len: int = 15,
    min_threshold: int = 3,
) -> list[str]:
    if len(texts) < min_threshold:
        return texts

    threshold = max(min_threshold, ceil(len(texts) * doc_fraction))
    line_counts: Counter[str] = Counter()
    for text in texts:
        doc_lines = {_boilerplate_key(line, min_len=min_len) for line in text.splitlines()}
        line_counts.update(key for key in doc_lines if key)

    boilerplate = {line for line, count in line_counts.items() if count >= threshold}
    if not boilerplate:
        return texts

    out: list[str] = []
    for text in texts:
        lines = [
            line
            for line in text.splitlines()
            if _boilerplate_key(line, min_len=min_len) not in boilerplate
        ]
        out.append(re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip())
    return out


def _boilerplate_key(line: str, *, min_len: int) -> str | None:
    key = re.sub(r"\s+", " ", line).strip().casefold()
    if len(key) < min_len:
        return None
    return key


def repair_hyphenated_line_breaks(text: str) -> str:
    return re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)


def strip_page_artifacts(text: str) -> str:
    lines = [line for line in text.splitlines() if not PAGE_ARTIFACT_RE.match(line)]
    return "\n".join(lines)


def strip_bibliography(text: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if BIBLIOGRAPHY_RE.match(line):
            return "\n".join(lines[:index]).strip()
    return text


def strip_cover_page(text: str) -> str:
    blocks = [block.strip() for block in re.split(r"\n\s*\n+", text.strip()) if block.strip()]
    if len(blocks) < 2:
        return text

    first = blocks[0]
    first_lower = first.casefold()
    keyword_hits = sum(1 for keyword in COVER_KEYWORDS if keyword in first_lower)
    if len(first) <= 900 and keyword_hits >= 2:
        return "\n\n".join(blocks[1:])
    return text
