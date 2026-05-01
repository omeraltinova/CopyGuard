from __future__ import annotations

import asyncio
import email.utils
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx

from backend.config import get_config, resolve_settings_effective

_log = logging.getLogger(__name__)

# OpenRouter attribution (dashboard / rankings — see https://openrouter.ai/docs)
OPENROUTER_X_TITLE = "CopyGuard"
OPENROUTER_HTTP_REFERER = "https://github.com/omeraltinova/ai-homework-project"
DEFAULT_API_BASE = "https://openrouter.ai/api/v1"
CHAT_COMPLETIONS_PATH = "/chat/completions"
ANTHROPIC_MESSAGES_PATH = "/messages"
MODELS_PATH = "/models"


@dataclass(frozen=True)
class LLMConfig:
    model: str
    api_key: str | None
    provider: str = "openrouter"
    api_base: str = DEFAULT_API_BASE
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
            raise LLMConfigurationError("LLM API key ayarlanmamış.")

        use_anthropic = uses_anthropic_messages(self.config.provider, self.config.api_base)
        url = messages_url(self.config.api_base) if use_anthropic else chat_completions_url(self.config.api_base)
        payload = (
            _anthropic_payload(self.config, messages)
            if use_anthropic
            else _chat_completions_payload(self.config, messages)
        )
        headers = _request_headers(self.config, use_anthropic=use_anthropic, json_body=True)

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
                            "LLM API rate limit aşımı (429 Too Many Requests).",
                            retry_after_seconds=retry_after,
                        )
                    if 400 <= response.status_code < 500:
                        _log.error(
                            "LLM API %d hatası | provider=%s | model=%s | key=%s... | body=%s",
                            response.status_code,
                            self.config.provider,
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
                    return _chat_response_content(data, use_anthropic=use_anthropic)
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
                    "LLM API çağrısı geçici hata verdi (%s/%s); %.1f sn sonra tekrar denenecek: %s",
                    attempt + 1,
                    max_attempts,
                    delay,
                    last_error,
                )
                await asyncio.sleep(delay)

        if isinstance(last_error, LLMRateLimitError):
            raise LLMRateLimitError(
                "LLM API rate limiti aşıldı; tekrar denemeler tükendi.",
                retry_after_seconds=last_error.retry_after_seconds,
            ) from last_error
        if isinstance(last_error, LLMProviderError):
            raise last_error
        raise RuntimeError("LLM API çağrısı başarısız oldu.") from last_error

    async def list_models(self) -> list[dict[str, Any]]:
        use_anthropic = uses_anthropic_messages(self.config.provider, self.config.api_base)
        url = models_url(self.config.api_base, self.config.provider)
        headers = _request_headers(self.config, use_anthropic=use_anthropic, json_body=False)

        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            response = await client.get(url, headers=headers)
            if 400 <= response.status_code < 500:
                raise LLMProviderError(
                    _client_error_message(response),
                    status_code=response.status_code,
                    response_text=response.text[:1000],
                )
            if response.status_code >= 500:
                response.raise_for_status()
            return _parse_models_response(response.json())


def llm_config_from_settings(stored: dict) -> LLMConfig:
    merged = resolve_settings_effective(stored)
    llm = merged.get("llm", {})
    cfg = get_config()
    return LLMConfig(
        model=llm.get("model") or "anthropic/claude-3.5-haiku",
        api_key=cfg.llm_api_key or cfg.openrouter_api_key,
        provider=str(llm.get("provider") or "openrouter"),
        api_base=llm.get("api_base") or DEFAULT_API_BASE,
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


def chat_completions_url(api_base: str | None) -> str:
    return _endpoint_url(api_base, CHAT_COMPLETIONS_PATH)


def messages_url(api_base: str | None) -> str:
    return _endpoint_url(api_base, ANTHROPIC_MESSAGES_PATH)


def models_url(api_base: str | None, provider: str | None = None) -> str:
    _ = provider
    return _endpoint_url(api_base, MODELS_PATH)


def uses_anthropic_messages(provider: str | None, api_base: str | None) -> bool:
    provider_key = (provider or "").lower()
    if "anthropic" in provider_key:
        return True
    host = urlsplit((api_base or "").strip()).netloc.lower()
    return "anthropic.com" in host


def _chat_completions_payload(config: LLMConfig, messages: list[dict[str, str]]) -> dict[str, Any]:
    return {
        "model": config.model,
        "messages": messages,
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
        "response_format": {"type": "json_object"},
    }


def _anthropic_payload(config: LLMConfig, messages: list[dict[str, str]]) -> dict[str, Any]:
    system_parts: list[str] = []
    anthropic_messages: list[dict[str, str]] = []
    for message in messages:
        role = message.get("role")
        content = message.get("content") or ""
        if role == "system":
            system_parts.append(content)
        elif role in {"user", "assistant"}:
            anthropic_messages.append({"role": role, "content": content})

    payload: dict[str, Any] = {
        "model": config.model,
        "messages": anthropic_messages or [{"role": "user", "content": "{}"}],
        "temperature": config.temperature,
        "max_tokens": config.max_tokens,
    }
    if system_parts:
        payload["system"] = "\n\n".join(system_parts)
    return payload


def _request_headers(
    config: LLMConfig,
    *,
    use_anthropic: bool,
    json_body: bool,
) -> dict[str, str]:
    headers = {
        "X-Title": OPENROUTER_X_TITLE,
        "HTTP-Referer": OPENROUTER_HTTP_REFERER,
    }
    if json_body:
        headers["Content-Type"] = "application/json"
    if use_anthropic:
        headers["anthropic-version"] = "2023-06-01"
        if config.api_key:
            headers["x-api-key"] = config.api_key
    elif config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    return headers


def _chat_response_content(data: Any, *, use_anthropic: bool) -> str:
    if not use_anthropic:
        return str(data["choices"][0]["message"]["content"])
    content = data["content"]
    if isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                return item["text"]
    raise KeyError("content.text")


def _endpoint_url(api_base: str | None, endpoint_path: str) -> str:
    url = (api_base or DEFAULT_API_BASE).strip() or DEFAULT_API_BASE
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    for known_path in (CHAT_COMPLETIONS_PATH, ANTHROPIC_MESSAGES_PATH, MODELS_PATH):
        if path.endswith(known_path):
            base_path = path[: -len(known_path)]
            return urlunsplit(parts._replace(path=f"{base_path}{endpoint_path}"))
    return urlunsplit(parts._replace(path=f"{path}/{endpoint_path.lstrip('/')}"))


def _parse_models_response(data: Any) -> list[dict[str, Any]]:
    items = data.get("data") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return []

    models: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        model: dict[str, Any]
        if isinstance(item, str):
            model = {"id": item}
        elif isinstance(item, dict):
            model_id = item.get("id")
            if not isinstance(model_id, str) or not model_id.strip():
                continue
            model = {"id": model_id}
            name = item.get("name") or item.get("display_name")
            if isinstance(name, str) and name and name != model_id:
                model["name"] = name
            context_length = _int_or_none(
                item.get("context_length")
                or item.get("context_window")
                or item.get("max_context_length")
            )
            if context_length is not None:
                model["context_length"] = context_length
        else:
            continue

        if model["id"] in seen:
            continue
        seen.add(model["id"])
        models.append(model)
    return models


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
        return "LLM API key geçersiz veya yetkisiz (401)."
    if response.status_code == 402:
        return "LLM API ödeme/kredi hatası (402). Hesap bakiyesini veya model ücretini kontrol edin."
    if response.status_code == 403:
        return "LLM API erişim hatası (403). API key veya model erişimini kontrol edin."
    if response.status_code == 404:
        return "LLM API modeli veya endpoint bulunamadı (404). Model adını kontrol edin."
    return f"LLM API istemci hatası ({response.status_code})."


def _int_setting(value: Any, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _float_setting(value: Any, default: float) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
