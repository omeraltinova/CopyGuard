import httpx
import pytest

from backend.ai import llm_client
from backend.ai.llm_client import LLMConfig, LLMProviderError, LLMRateLimitError, OpenRouterClient


async def test_chat_json_retries_429_using_backoff(monkeypatch) -> None:
    calls = 0
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"Retry-After": "0"}, request=request)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok":true}'}}]},
            request=request,
        )

    monkeypatch.setattr(llm_client.asyncio, "sleep", fake_sleep)
    client = OpenRouterClient(
        LLMConfig(
            model="test/model",
            api_key="sk-or-v1-test",
            max_retries=1,
            retry_base_seconds=0.25,
            retry_max_seconds=5.0,
        ),
        transport=httpx.MockTransport(handler),
    )

    content = await client.chat_json([{"role": "user", "content": "json"}])

    assert content == '{"ok":true}'
    assert calls == 2
    assert sleeps == [0.25]


async def test_chat_json_accepts_full_chat_completions_url() -> None:
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"ok":true}'}}]},
            request=request,
        )

    client = OpenRouterClient(
        LLMConfig(
            model="test/model",
            api_key="sk-or-v1-test",
            api_base="https://example.test/custom/v1/chat/completions",
        ),
        transport=httpx.MockTransport(handler),
    )

    await client.chat_json([{"role": "user", "content": "json"}])

    assert requested_urls == ["https://example.test/custom/v1/chat/completions"]


async def test_list_models_uses_models_endpoint_from_full_chat_url() -> None:
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(
            200,
            json={
                "data": [
                    {"id": "provider/first", "name": "First Model", "context_length": 128000},
                    {"id": "provider/second"},
                ]
            },
            request=request,
        )

    client = OpenRouterClient(
        LLMConfig(
            model="test/model",
            api_key="sk-or-v1-test",
            api_base="https://example.test/custom/v1/chat/completions",
        ),
        transport=httpx.MockTransport(handler),
    )

    models = await client.list_models()

    assert requested_urls == ["https://example.test/custom/v1/models"]
    assert models == [
        {"id": "provider/first", "name": "First Model", "context_length": 128000},
        {"id": "provider/second"},
    ]


async def test_anthropic_provider_uses_messages_api_and_x_api_key() -> None:
    requested: list[tuple[str, str | None, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested.append((str(request.url), request.headers.get("x-api-key"), request.read()))
        return httpx.Response(
            200,
            json={"content": [{"type": "text", "text": '{"ok":true}'}]},
            request=request,
        )

    client = OpenRouterClient(
        LLMConfig(
            model="claude-test",
            api_key="sk-ant-test",
            provider="anthropic",
            api_base="https://api.anthropic.com/v1",
        ),
        transport=httpx.MockTransport(handler),
    )

    content = await client.chat_json(
        [
            {"role": "system", "content": "JSON only"},
            {"role": "user", "content": "Ping"},
        ]
    )

    assert content == '{"ok":true}'
    assert requested[0][0] == "https://api.anthropic.com/v1/messages"
    assert requested[0][1] == "sk-ant-test"


async def test_chat_json_raises_rate_limit_when_retries_exhausted() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "0"}, request=request)

    client = OpenRouterClient(
        LLMConfig(model="test/model", api_key="sk-or-v1-test", max_retries=0),
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMRateLimitError):
        await client.chat_json([{"role": "user", "content": "json"}])


async def test_chat_json_raises_clear_payment_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, text="credits required", request=request)

    client = OpenRouterClient(
        LLMConfig(model="test/model", api_key="sk-or-v1-test", max_retries=3),
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(LLMProviderError) as exc:
        await client.chat_json([{"role": "user", "content": "json"}])

    assert exc.value.status_code == 402
    assert "ödeme/kredi" in str(exc.value)
