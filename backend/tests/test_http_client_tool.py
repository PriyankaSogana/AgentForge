
import pytest

from core.base.base_types import ExecutionContext
from core.security.outbound_http import OutboundRequestDenied
from core.tools.tool_result import ToolResult
from tools.http_client.tool import HttpClientTool


@pytest.mark.asyncio
async def test_http_tool_rejects_missing_url():
    tool = HttpClientTool()

    result = await tool.execute(
        ExecutionContext(),
    )

    assert isinstance(result, ToolResult)
    assert result.success is False
    assert result.error == "A valid URL is required"


@pytest.mark.asyncio
async def test_http_tool_rejects_non_string_url():
    tool = HttpClientTool()

    result = await tool.execute(
        ExecutionContext(),
        url={"target": "https://example.com"},
    )

    assert result.success is False
    assert result.error == "A valid URL is required"


@pytest.mark.asyncio
async def test_http_tool_uses_secure_client(monkeypatch):
    calls = []

    class FakeSecureHTTPClient:
        async def get(self, url):
            calls.append(url)
            return {
                "destination_host": "example.com",
                "status_code": 200,
                "headers": {"content-type": "text/plain"},
                "body": "hello",
                "bytes_received": 5,
            }

    monkeypatch.setattr(
        "tools.http_client.tool.SecureHTTPClient",
        FakeSecureHTTPClient,
    )

    context = ExecutionContext()

    result = await HttpClientTool().execute(
        context,
        url="https://example.com/",
    )

    assert result.success is True
    assert calls == ["https://example.com/"]
    assert result.output["body"] == "hello"
    assert result.metadata["network_policy"] == "validated_and_ip_pinned"


@pytest.mark.asyncio
async def test_http_tool_returns_safe_policy_error(monkeypatch):
    class FakeSecureHTTPClient:
        async def get(self, url):
            raise OutboundRequestDenied("Private destinations are blocked")

    monkeypatch.setattr(
        "tools.http_client.tool.SecureHTTPClient",
        FakeSecureHTTPClient,
    )

    result = await HttpClientTool().execute(
        ExecutionContext(),
        url="http://127.0.0.1/",
    )

    assert result.success is False
    assert result.error == "Private destinations are blocked"


@pytest.mark.asyncio
async def test_http_tool_does_not_expose_unexpected_exception(monkeypatch):
    class FakeSecureHTTPClient:
        async def get(self, url):
            raise RuntimeError("secret internal exception details")

    monkeypatch.setattr(
        "tools.http_client.tool.SecureHTTPClient",
        FakeSecureHTTPClient,
    )

    result = await HttpClientTool().execute(
        ExecutionContext(),
        url="https://example.com/",
    )

    assert result.success is False
    assert result.error == "Outbound HTTP request failed"
    assert "secret internal exception details" not in result.error
