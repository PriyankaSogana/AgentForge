
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import providers.gemini.provider as gemini_module
from config.settings import settings
from core.providers import ProviderConfig
from providers.gemini import GeminiProvider


class FakeResponse:
    text = "Gemini response"

    usage_metadata = SimpleNamespace(
        prompt_token_count=10,
        candidates_token_count=20,
        total_token_count=30,
    )


@pytest.fixture
def provider(monkeypatch):
    client = MagicMock()
    client.aio.models.generate_content = AsyncMock(
        return_value=FakeResponse()
    )
    client.aio.models.get = AsyncMock(
        return_value=SimpleNamespace(name="test-model")
    )
    client.aio.aclose = AsyncMock()

    monkeypatch.setattr(
        gemini_module.genai,
        "Client",
        lambda **kwargs: client,
    )

    instance = gemini_module.GeminiProvider(
        ProviderConfig(
            name="gemini",
            model="test-model",
            api_key="test-key",
        )
    )

    return instance, client


def test_generate_returns_provider_response(provider):
    instance, client = provider

    result = asyncio.run(
        instance.generate("Hello", None)
    )

    assert result.content == "Gemini response"
    assert result.provider == "gemini"
    assert result.model == "test-model"
    assert result.metadata["total_token_count"] == 30

    client.aio.models.generate_content.assert_awaited_once()


def test_generate_without_api_key(monkeypatch):
    instance = gemini_module.GeminiProvider(
        ProviderConfig(
            name="gemini",
            model="test-model",
            api_key="",
        )
    )

    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        asyncio.run(instance.generate("Hello", None))


def test_health_check_success_and_cache(provider):
    instance, client = provider

    first = asyncio.run(instance.health_check())
    second = asyncio.run(instance.health_check())

    assert first.healthy is True
    assert second.healthy is True

    client.aio.models.get.assert_awaited_once()


def test_health_check_failure_redacts_api_key(provider):
    instance, client = provider

    client.aio.models.get.side_effect = Exception(
        "Invalid API key test-key"
    )

    health = asyncio.run(instance.health_check())

    assert health.healthy is False
    assert "test-key" not in health.message


def test_health_check_timeout(provider, monkeypatch):
    instance, client = provider

    monkeypatch.setattr(
        settings,
        "PROVIDER_HEALTH_TIMEOUT_SECONDS",
        0.01,
    )

    async def slow_get(**kwargs):
        await asyncio.sleep(1)

    client.aio.models.get = slow_get

    health = asyncio.run(instance.health_check())

    assert health.healthy is False
    assert "timed out" in health.message


def test_generate_empty_response(provider):
    instance, client = provider

    client.aio.models.generate_content.return_value = SimpleNamespace(
        text=None,
        usage_metadata=None,
    )

    with pytest.raises(RuntimeError, match="no text"):
        asyncio.run(instance.generate("Hello", None))


def test_client_close(provider):
    instance, client = provider

    asyncio.run(instance.close())

    client.aio.aclose.assert_awaited_once()
    assert instance._client is None
