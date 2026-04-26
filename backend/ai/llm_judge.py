from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol

from backend.ai.llm_client import LLMConfig, OpenRouterClient
from backend.ai.prompts import JUDGE_SYSTEM, build_judge_user_prompt

VALID_CATEGORIES = {"kelime_kopya", "paraphrase", "ortak_kaynak", "rastlanti"}


class JsonChatClient(Protocol):
    async def chat_json(self, messages: list[dict[str, str]]) -> str:
        ...


@dataclass(frozen=True)
class LLMJudgeResult:
    category: str
    confidence: float
    explanation: str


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


def parse_judge_response(content: str) -> LLMJudgeResult:
    data = json.loads(_extract_json(content))
    category = str(data.get("kategori") or data.get("category") or "").strip()
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Geçersiz LLM kategorisi: {category!r}")

    confidence = float(data.get("guven", data.get("confidence", 0.0)))
    confidence = max(0.0, min(1.0, confidence))
    explanation = str(data.get("aciklama") or data.get("explanation") or "").strip()
    return LLMJudgeResult(category=category, confidence=confidence, explanation=explanation)


def _extract_json(content: str) -> str:
    text = content.strip()
    if text.startswith("{") and text.endswith("}"):
        return text
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("LLM yanıtında JSON bulunamadı.")
    return text[start : end + 1]
