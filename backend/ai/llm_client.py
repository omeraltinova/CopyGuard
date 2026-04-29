from __future__ import annotations

import asyncio
import email.utils
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx

from backend.config import get_config, resolve_settings_effective

_log = logging.getLogger(__name__)

# OpenRouter attribution (dashboard / rankings — see https://openrouter.ai/docs)
OPENROUTER_X_TITLE = "CopyGuard"
OPENROUTER_HTTP_REFERER = "https://github.com/omeraltinova/ai-homework-project"


@dataclass(frozen=True)
class LLMConfig:
    model: str
    api_key: str | None
    api_base: str = "https://openrouter.ai/api/v1"
    max_tokens: int = 1000
    temperature: float = 0.0
    max_retries: int = 5
    retry_base_seconds: float = 2.0
    retry_max_seconds: float = 60.0
    request_delay_seconds: float = 1.25


class LLMConfigurationError(RuntimeError):
    pass


class LLMProviderError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None, response_text: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.response_text = response_text


class LLMRateLimitError(RuntimeError):
    def __init__(self, message: str, retry_after_seconds: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class OpenRouterClient:
    def __init__(
        self,
        config: LLMConfig,
        timeout: float = 45.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config
        self.timeout = timeout
        self.transport = transport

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
            "X-Title": OPENROUTER_X_TITLE,
            "HTTP-Referer": OPENROUTER_HTTP_REFERER,
        }

        last_error: Exception | None = None
        max_attempts = max(1, self.config.max_retries + 1)
        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(max_attempts):
                retryable = False
                try:
                    response = await client.post(url, json=payload, headers=headers)
                    if response.status_code == 429:
                        retry_after = _retry_after_seconds(response.headers)
                        raise LLMRateLimitError(
                            "OpenRouter rate limit aşımı (429 Too Many Requests).",
                            retry_after_seconds=retry_after,
                        )
                    if 400 <= response.status_code < 500:
                        _log.error(
                            "OpenRouter %d hatası | model=%s | key=%s... | body=%s",
                            response.status_code,
                            self.config.model,
                            (self.config.api_key or "")[:12],
                            response.text[:500],
                        )
                        raise LLMProviderError(
                            _client_error_message(response),
                            status_code=response.status_code,
                            response_text=response.text[:1000],
                        )
                    if response.status_code >= 500:
                        response.raise_for_status()
                    data = response.json()
                    return str(data["choices"][0]["message"]["content"])
                except LLMRateLimitError as exc:
                    last_error = exc
                    retryable = True
                except LLMProviderError as exc:
                    last_error = exc
                except (httpx.TimeoutException, httpx.RequestError) as exc:
                    last_error = exc
                    retryable = True
                except httpx.HTTPStatusError as exc:
                    last_error = exc
                    retryable = exc.response.status_code >= 500
                except (KeyError, IndexError, ValueError) as exc:
                    last_error = exc

                if attempt == max_attempts - 1 or not retryable:
                    break

                delay = _retry_delay_seconds(self.config, attempt, last_error)
                _log.warning(
                    "OpenRouter çağrısı geçici hata verdi (%s/%s); %.1f sn sonra tekrar denenecek: %s",
                    attempt + 1,
                    max_attempts,
                    delay,
                    last_error,
                )
                await asyncio.sleep(delay)

        if isinstance(last_error, LLMRateLimitError):
            raise LLMRateLimitError(
                "OpenRouter rate limiti aşıldı; tekrar denemeler tükendi.",
                retry_after_seconds=last_error.retry_after_seconds,
            ) from last_error
        if isinstance(last_error, LLMProviderError):
            raise last_error
        raise RuntimeError("OpenRouter çağrısı başarısız oldu.") from last_error


def llm_config_from_settings(stored: dict) -> LLMConfig:
    merged = resolve_settings_effective(stored)
    llm = merged.get("llm", {})
    cfg = get_config()
    return LLMConfig(
        model=llm.get("model") or "anthropic/claude-3.5-haiku",
        api_key=cfg.openrouter_api_key,
        api_base=llm.get("api_base") or "https://openrouter.ai/api/v1",
        max_tokens=int(llm.get("max_tokens") or 1000),
        temperature=float(llm.get("temperature") or 0.0),
        max_retries=max(
            0,
            _int_setting(
                cfg.llm_max_retries if cfg.llm_max_retries is not None else llm.get("max_retries"),
                5,
            ),
        ),
        retry_base_seconds=max(
            0.0,
            _float_setting(
                (
                    cfg.llm_retry_base_seconds
                    if cfg.llm_retry_base_seconds is not None
                    else llm.get("retry_base_seconds")
                ),
                2.0,
            ),
        ),
        retry_max_seconds=max(
            0.0,
            _float_setting(
                (
                    cfg.llm_retry_max_seconds
                    if cfg.llm_retry_max_seconds is not None
                    else llm.get("retry_max_seconds")
                ),
                60.0,
            ),
        ),
        request_delay_seconds=max(
            0.0,
            _float_setting(
                (
                    cfg.llm_request_delay_seconds
                    if cfg.llm_request_delay_seconds is not None
                    else llm.get("request_delay_seconds")
                ),
                1.25,
            ),
        ),
    )


def _retry_after_seconds(headers: httpx.Headers) -> float | None:
    value = headers.get("Retry-After")
    if not value:
        return None

    try:
        return max(0.0, float(value))
    except ValueError:
        pass

    try:
        retry_at = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None

    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=timezone.utc)
    return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def _retry_delay_seconds(config: LLMConfig, attempt: int, error: Exception | None) -> float:
    max_delay = max(0.0, config.retry_max_seconds)
    base_delay = min(max_delay, max(0.0, config.retry_base_seconds) * (2**attempt))
    if isinstance(error, LLMRateLimitError) and error.retry_after_seconds is not None:
        return min(max_delay, max(base_delay, error.retry_after_seconds))
    return base_delay


def _client_error_message(response: httpx.Response) -> str:
    if response.status_code == 401:
        return "OpenRouter API key geçersiz veya yetkisiz (401)."
    if response.status_code == 402:
        return "OpenRouter ödeme/kredi hatası (402). Hesap bakiyesini veya model ücretini kontrol edin."
    if response.status_code == 403:
        return "OpenRouter erişim hatası (403). API key veya model erişimini kontrol edin."
    if response.status_code == 404:
        return "OpenRouter modeli veya endpoint bulunamadı (404). Model adını kontrol edin."
    return f"OpenRouter istemci hatası ({response.status_code})."


def _int_setting(value: Any, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _float_setting(value: Any, default: float) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
