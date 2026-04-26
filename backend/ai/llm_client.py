from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import httpx

from backend.config import get_config


@dataclass(frozen=True)
class LLMConfig:
    model: str
    api_key: str | None
    api_base: str = "https://openrouter.ai/api/v1"
    max_tokens: int = 1000
    temperature: float = 0.0


class LLMConfigurationError(RuntimeError):
    pass


class OpenRouterClient:
    def __init__(self, config: LLMConfig, timeout: float = 45.0) -> None:
        self.config = config
        self.timeout = timeout

    async def chat_json(self, messages: list[dict[str, str]]) -> str:
        if not self.config.api_key:
            raise LLMConfigurationError("OpenRouter API key ayarlanmamış.")

        url = f"{self.config.api_base.rstrip('/')}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://127.0.0.1:8000",
            "X-Title": "Kopya Tespit",
        }

        last_error: Exception | None = None
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for attempt in range(3):
                try:
                    response = await client.post(url, json=payload, headers=headers)
                    if response.status_code == 429 or response.status_code >= 500:
                        response.raise_for_status()
                    if response.status_code >= 400:
                        response.raise_for_status()
                    data = response.json()
                    return str(data["choices"][0]["message"]["content"])
                except (httpx.TimeoutException, httpx.HTTPStatusError, KeyError, IndexError) as exc:
                    last_error = exc
                    if attempt == 2:
                        break
                    await asyncio.sleep(0.5 * (2**attempt))

        raise RuntimeError("OpenRouter çağrısı başarısız oldu.") from last_error


def llm_config_from_settings(settings: dict) -> LLMConfig:
    llm = settings.get("llm", {})
    return LLMConfig(
        model=llm.get("model") or "anthropic/claude-3.5-haiku",
        api_key=get_config().openrouter_api_key,
        api_base=llm.get("api_base") or "https://openrouter.ai/api/v1",
        max_tokens=int(llm.get("max_tokens") or 1000),
        temperature=float(llm.get("temperature") or 0.0),
    )
