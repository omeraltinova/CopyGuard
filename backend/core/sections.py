from __future__ import annotations

import re
from typing import Dict, List

SECTION_PATTERNS: Dict[str, List[str]] = {
    "problem": [
        r"problem\s*tan[ıi]m[ıi]",
        r"problemin\s*tan[ıi]m[ıi]",
        r"giri[şs]",
        r"problem\s+definition",
        r"problem\s+statement",
        r"introduction",
        r"motivasyon",
    ],
    "literature": [
        r"literat[üu]r(?:\s+taramas[ıi]|de)?",
        r"ilgili\s+[çc]al[ıi][şs]malar",
        r"arka\s*plan",
        r"y[öo]ntemler",
        r"literature\s+review",
        r"related\s+work",
        r"background",
        r"prior\s+work",
        r"methods?",
    ],
    "results": [
        r"sonu[çc]lar(?:\s+ve\s+tart[ıi][şs]ma)?",
        r"bulgular",
        r"deneyler",
        r"deneysel\s+sonu[çc]lar",
        r"elde\s+edilen\s+sonu[çc]lar",
        r"results(?:\s+and\s+discussion)?",
        r"findings",
        r"experimental\s+results",
        r"evaluation",
    ],
    "limitations": [
        r"eksiklikler",
        r"k[ıi]s[ıi]tl(?:ar|amalar)",
        r"s[ıi]n[ıi]rlamalar",
        r"problemler",
        r"zorluklar",
        r"limitations",
        r"challenges",
        r"shortcomings",
        r"open\s+problems",
    ],
    "future_work": [
        r"gelecek\s+(?:[çc]al[ıi][şs]malar|ara[şs]t[ıi]rmalar)",
        r"gelecek",
        r"gelecekte\s+yap[ıi]labilecekler",
        r"[öo]neriler",
        r"future\s+work",
        r"future\s+research",
        r"future\s+directions",
        r"next\s+steps",
        r"conclusion(?:\s+and\s+future\s+work)?",
    ],
}

SECTION_ORDER = ["problem", "literature", "results", "limitations", "future_work"]


def detect_sections(text: str) -> Dict[str, str]:
    """Detect the 5 canonical assignment sections in the given text (TR or EN).

    Returns {section_name -> body_text}. Missing sections are absent from the dict.
    Numeric and Roman-numeral heading prefixes are accepted.
    """
    parts = []
    for name in SECTION_ORDER:
        alternatives = "|".join(SECTION_PATTERNS[name])
        prefix = r"(?:(?:b[öo]l[üu]m\s+)?(?:\d+|[ivxIVX]+)[\.\)]\s*|\[\s*\d+\s*\]\s*)?"
        parts.append(rf"(?P<{name}>^\s*{prefix}(?:{alternatives})\s*[:\.\-]?\s*$)")
    pattern = re.compile("|".join(parts), flags=re.MULTILINE | re.IGNORECASE)

    matches = list(pattern.finditer(text))
    if not matches:
        return {}

    sections: Dict[str, str] = {}
    for i, m in enumerate(matches):
        name = next((g for g in SECTION_ORDER if m.group(g) is not None), None)
        if name is None or name in sections:
            continue
        body_start = m.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[body_start:body_end].strip()
        if body:
            sections[name] = body
    return sections
