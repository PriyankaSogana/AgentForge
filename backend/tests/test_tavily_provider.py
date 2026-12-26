
import json

import pytest

from providers.tavily.provider import (
    TavilyProviderError,
    TavilySearchProvider,
)


class FakeHTTPClient:

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    async def post_json(self, url, payload, **kwargs):
        self.calls.append({
            "url": url,
            "payload": payload,
            "kwargs": kwargs,
        })

        if self.error:
            raise self.error

        return self.response


@pytest.mark.asyncio
async def test_tavily_search_returns_normalized_results():
    response_data = {
        "answer": "AgentForge is an autonomous AI workforce platform.",
        "results": [
            {
                "title": "AgentForge Research",
                "url": "https://example.com/research",
                "content": "Research content.",
                "score": 0.95,
            }
        ],
    }

    http = FakeHTTPClient({
        "status_code": 200,
        "body": json.dumps(response_data),
    })

    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=http,
    )

    result = await provider.search("AgentForge AI")

    assert result["provider"] == "tavily"
    assert result["result_count"] == 1
    assert result["results"][0]["title"] == "AgentForge Research"
    assert result["results"][0]["score"] == 0.95

    call = http.calls[0]
    assert call["url"] == "https://api.tavily.com/search"
    assert call["payload"]["query"] == "AgentForge AI"
    assert call["kwargs"]["authorization"] == "Bearer test-key"


@pytest.mark.asyncio
async def test_tavily_missing_api_key_fails_honestly():
    provider = TavilySearchProvider(
        api_key=None,
        http_client=FakeHTTPClient(),
    )

    with pytest.raises(TavilyProviderError, match="not configured"):
        await provider.search("test")


@pytest.mark.asyncio
async def test_tavily_rejects_empty_query():
    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=FakeHTTPClient(),
    )

    with pytest.raises(TavilyProviderError):
        await provider.search("  ")


@pytest.mark.asyncio
async def test_tavily_rejects_oversized_query():
    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=FakeHTTPClient(),
    )

    with pytest.raises(TavilyProviderError, match="400-character"):
        await provider.search("x" * 401)


@pytest.mark.asyncio
async def test_tavily_handles_authentication_failure():
    http = FakeHTTPClient({
        "status_code": 401,
        "body": "{}",
    })

    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=http,
    )

    with pytest.raises(TavilyProviderError, match="authentication"):
        await provider.search("test")


@pytest.mark.asyncio
async def test_tavily_handles_rate_limit():
    http = FakeHTTPClient({
        "status_code": 429,
        "body": "{}",
    })

    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=http,
    )

    with pytest.raises(TavilyProviderError, match="rate limit"):
        await provider.search("test")


@pytest.mark.asyncio
async def test_tavily_rejects_invalid_json():
    http = FakeHTTPClient({
        "status_code": 200,
        "body": "not-json",
    })

    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=http,
    )

    with pytest.raises(TavilyProviderError, match="invalid JSON"):
        await provider.search("test")


@pytest.mark.asyncio
async def test_tavily_filters_invalid_search_results():
    response_data = {
        "answer": "Example answer",
        "results": [
            {
                "title": "Valid result",
                "url": "https://example.com",
                "content": "Valid content",
                "score": 0.9,
            },
            {
                "title": "",
                "url": "invalid-url",
                "content": "Invalid result",
                "score": 0.2,
            },
            "invalid-item",
        ],
    }

    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=FakeHTTPClient({
            "status_code": 200,
            "body": json.dumps(response_data),
        }),
    )

    result = await provider.search("test")

    assert result["result_count"] == 1
    assert result["results"][0]["title"] == "Valid result"


@pytest.mark.asyncio
async def test_tavily_health_check_reports_missing_key():
    provider = TavilySearchProvider(
        api_key=None,
        http_client=FakeHTTPClient(),
    )

    result = await provider.health_check()

    assert result["healthy"] is False
    assert result["status"] == "not_configured"


def test_tavily_rejects_invalid_search_depth():
    with pytest.raises(ValueError):
        TavilySearchProvider(
            api_key="test-key",
            search_depth="invalid",
            http_client=FakeHTTPClient(),
        )


def test_tavily_rejects_invalid_max_results():
    with pytest.raises(ValueError):
        TavilySearchProvider(
            api_key="test-key",
            max_results=100,
            http_client=FakeHTTPClient(),
        )


@pytest.mark.asyncio
async def test_tavily_health_check_does_not_claim_reachability_from_key_alone():
    provider = TavilySearchProvider(
        api_key="test-key",
        http_client=FakeHTTPClient(),
    )
    result = await provider.health_check()
    assert result["healthy"] is False
    assert result["status"] == "configured_unverified"


def test_tavily_filters_malformed_and_non_public_source_urls():
    normalized = TavilySearchProvider._normalize_response({
        "results": [
            {"title": "Valid", "url": "https://example.com/article",
             "content": "Evidence", "score": 0.9},
            {"title": "Credentials", "url": "https://user:pass@example.com/",
             "content": "Rejected", "score": 0.5},
            {"title": "Localhost", "url": "http://127.0.0.1/",
             "content": "Rejected", "score": 0.5},
            {"title": "Bad port", "url": "https://example.com:8443/",
             "content": "Rejected", "score": 0.5},
            {"title": "Fragment", "url": "https://example.com/#section",
             "content": "Rejected", "score": 0.5},
        ],
    })
    assert normalized["result_count"] == 1
    assert normalized["results"][0]["url"] == "https://example.com/article"


def test_tavily_non_finite_scores_are_discarded():
    normalized = TavilySearchProvider._normalize_response({
        "results": [
            {"title": "Valid URL", "url": "https://example.com/",
             "content": "Evidence", "score": float("nan")},
        ],
    })
    assert normalized["results"][0]["score"] is None
