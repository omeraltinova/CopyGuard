from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from backend.ai.llm_client import LLMConfig, OpenRouterClient
from backend.ai.prompts import (
    FULL_AI_COMPARE_SYSTEM,
    JUDGE_SYSTEM,
    build_full_compare_user_prompt,
    build_judge_user_prompt,
)

VALID_CATEGORIES = {"kelime_kopya", "paraphrase", "ortak_kaynak", "rastlanti"}


class JsonChatClient(Protocol):
    async def chat_json(self, messages: list[dict[str, str]]) -> str:
        ...


@dataclass(frozen=True)
class LLMEvidence:
    kind: str
    text_a: str
    text_b: str


@dataclass(frozen=True)
class LLMJudgeResult:
    category: str
    confidence: float
    explanation: str
    evidence: tuple[LLMEvidence, ...] = ()


async def judge_pair(
    text_a: str,
    text_b: str,
    matched_excerpts: str,
    minhash_score: float | None,
    embedding_score: float | None,
    config: LLMConfig,
    client: JsonChatClient | None = None,
) -> LLMJudgeResult:
    chat_client = client or OpenRouterClient(config)
    content = await chat_client.chat_json(
        [
            {"role": "system", "content": JUDGE_SYSTEM},
            {
                "role": "user",
                "content": build_judge_user_prompt(
                    text_a=text_a,
                    text_b=text_b,
                    matched_excerpts=matched_excerpts,
                    minhash_score=minhash_score,
                    embedding_score=embedding_score,
                ),
            },
        ]
    )
    return parse_judge_response(content)


async def judge_full_pair(
    *,
    name_a: str,
    text_a: str,
    a_truncated: bool,
    name_b: str,
    text_b: str,
    b_truncated: bool,
    config: LLMConfig,
    client: JsonChatClient | None = None,
) -> LLMJudgeResult:
    chat_client = client or OpenRouterClient(config)
    content = await chat_client.chat_json(
        [
            {"role": "system", "content": FULL_AI_COMPARE_SYSTEM},
            {
                "role": "user",
                "content": build_full_compare_user_prompt(
                    name_a=name_a,
                    text_a=text_a,
                    a_truncated=a_truncated,
                    name_b=name_b,
                    text_b=text_b,
                    b_truncated=b_truncated,
                ),
            },
        ]
    )
    return parse_judge_response(content)


def parse_judge_response(content: str) -> LLMJudgeResult:
    data = json.loads(_extract_json(content))
    category = str(data.get("kategori") or data.get("category") or "").strip()
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Geçersiz LLM kategorisi: {category!r}")

    confidence = float(data.get("guven", data.get("confidence", 0.0)))
    confidence = max(0.0, min(1.0, confidence))
    explanation = str(data.get("aciklama") or data.get("explanation") or "").strip()
    return LLMJudgeResult(
        category=category,
        confidence=confidence,
        explanation=explanation,
        evidence=_parse_evidence(data),
    )


def _extract_json(content: str) -> str:
    text = content.strip()
    if text.startswith("{") and text.endswith("}"):
        return text
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM yanıtında JSON bulunamadı.")
    return text[start : end + 1]


def _parse_evidence(data: dict) -> tuple[LLMEvidence, ...]:
    raw_items = data.get("kanitlar") or data.get("evidence") or []
    if not isinstance(raw_items, list):
        return ()

    items: list[LLMEvidence] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        kind = str(raw.get("tur") or raw.get("kind") or "semantic").strip()
        if kind not in {"exact", "semantic", "mixed"}:
            kind = "semantic"
        text_a = str(
            raw.get("a") or raw.get("text_a") or raw.get("excerpt_a") or raw.get("submission_a") or ""
        ).strip()
        text_b = str(
            raw.get("b") or raw.get("text_b") or raw.get("excerpt_b") or raw.get("submission_b") or ""
        ).strip()
        if text_a and text_b:
            items.append(LLMEvidence(kind=kind, text_a=text_a, text_b=text_b))
    return tuple(items)
