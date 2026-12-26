import pytest

from core.base.base_types import ExecutionContext
from core.tools.tool_result import ToolResult
from providers.tavily.provider import TavilyProviderError
from tools.web_search.tool import WebSearchTool


class FakeTavilyProvider:
    def __init__(self, response=None, error=None):
        self.response = response or {
            "provider": "tavily",
            "answer": "Python is a programming language.",
            "result_count": 1,
            "results": [
                {
                    "title": "Python",
                    "url": "https://www.python.org/",
                    "content": "Official Python website",
                    "score": 0.99,
                }
            ],
        }
        self.error = error

    async def search(self, query):
        if self.error:
            raise self.error
        return self.response

    async def health_check(self):
        return {
            "status": "configured_unverified",
            "healthy": False,
        }


@pytest.mark.asyncio
async def test_web_search_returns_tavily_results(monkeypatch):
    provider = FakeTavilyProvider()
    monkeypatch.setattr(
        "tools.web_search.tool.TavilySearchProvider",
        lambda: provider,
    )

    result = await WebSearchTool().execute(
        ExecutionContext(),
        query="Python programming",
    )

    assert isinstance(result, ToolResult)
    assert result.success is True
    assert result.tool_name == "web_search"
    assert result.input == {"query": "Python programming"}
    assert result.output["result_count"] == 1
    assert result.metadata["provider"] == "tavily"


@pytest.mark.asyncio
async def test_web_search_rejects_missing_query():
    result = await WebSearchTool().execute(ExecutionContext())

    assert result.success is False
    assert result.error == "A valid search query is required"


@pytest.mark.asyncio
async def test_web_search_rejects_non_string_query():
    result = await WebSearchTool().execute(
        ExecutionContext(),
        query={"query": "Python"},
    )

    assert result.success is False
    assert result.error == "A valid search query is required"


@pytest.mark.asyncio
async def test_web_search_rejects_query_over_400_characters():
    result = await WebSearchTool().execute(
        ExecutionContext(),
        query="x" * 401,
    )

    assert result.success is False
    assert result.error == "Search query must not exceed 400 characters"


@pytest.mark.asyncio
async def test_web_search_handles_tavily_provider_error(monkeypatch):
    provider = FakeTavilyProvider(
        error=TavilyProviderError("Tavily authentication failed")
    )
    monkeypatch.setattr(
        "tools.web_search.tool.TavilySearchProvider",
        lambda: provider,
    )

    result = await WebSearchTool().execute(
        ExecutionContext(),
        query="Python",
    )

    assert result.success is False
    assert result.error == "Tavily authentication failed"
    assert result.metadata["provider"] == "tavily"


@pytest.mark.asyncio
async def test_web_search_does_not_expose_unexpected_exception(monkeypatch):
    provider = FakeTavilyProvider(
        error=RuntimeError("internal secret details")
    )
    monkeypatch.setattr(
        "tools.web_search.tool.TavilySearchProvider",
        lambda: provider,
    )

    result = await WebSearchTool().execute(
        ExecutionContext(),
        query="Python",
    )

    assert result.success is False
    assert result.error == "Web search failed due to an internal error"
    assert "internal secret details" not in result.error


@pytest.mark.asyncio
async def test_web_search_health_check_delegates_to_provider(monkeypatch):
    provider = FakeTavilyProvider()
    monkeypatch.setattr(
        "tools.web_search.tool.TavilySearchProvider",
        lambda: provider,
    )

    result = await WebSearchTool().health_check()

    assert result["status"] == "configured_unverified"
    assert result["healthy"] is False


def test_web_search_input_schema_is_restricted():
    schema = WebSearchTool().input_schema

    assert schema["required"] == ["query"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["query"]["maxLength"] == 400
    assert schema["properties"]["query"]["minLength"] == 1
