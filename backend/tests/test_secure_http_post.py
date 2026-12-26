
import json

import httpx
import pytest
import gzip

from core.security.outbound_http import (
    OutboundRequestDenied,
    ValidatedDestination,
)
from core.security.secure_http_client import SecureHTTPClient


PUBLIC_DESTINATION = ValidatedDestination(
    url="https://api.tavily.com/search",
    hostname="api.tavily.com",
    port=443,
    scheme="https",
    resolved_addresses=("93.184.216.34",),
)

VALID_AUTH = "Bearer test-token"


class FakePolicy:
    def validate(self, url):
        return PUBLIC_DESTINATION


def make_client(handler, max_response_bytes=1024):
    def transport_factory(**kwargs):
        return httpx.MockTransport(handler)

    return SecureHTTPClient(
        policy=FakePolicy(),
        transport_factory=transport_factory,
        max_response_bytes=max_response_bytes,
    )


@pytest.mark.asyncio
async def test_post_json_sends_json_and_bearer_auth():
    async def handler(request):
        assert request.method == "POST"
        assert request.headers["content-type"] == "application/json"
        assert request.headers["authorization"] == VALID_AUTH

        payload = json.loads(request.content)
        assert payload["query"] == "AgentForge AI"

        return httpx.Response(
            200,
            json={"results": []},
        )

    client = make_client(handler)

    result = await client.post_json(
        PUBLIC_DESTINATION.url,
        {"query": "AgentForge AI"},
        authorization=VALID_AUTH,
    )

    assert result["status_code"] == 200
    assert json.loads(result["body"]) == {"results": []}


@pytest.mark.asyncio
async def test_post_json_rejects_non_dict_payload():
    client = make_client(
        lambda request: httpx.Response(200)
    )

    with pytest.raises(OutboundRequestDenied):
        await client.post_json(
            PUBLIC_DESTINATION.url,
            ["invalid"],
            authorization=VALID_AUTH,
        )


@pytest.mark.asyncio
async def test_post_json_rejects_invalid_authorization():
    client = make_client(
        lambda request: httpx.Response(200)
    )

    with pytest.raises(OutboundRequestDenied):
        await client.post_json(
            PUBLIC_DESTINATION.url,
            {"query": "test"},
            authorization="invalid",
        )


@pytest.mark.asyncio
async def test_post_json_rejects_oversized_request():
    client = make_client(
        lambda request: httpx.Response(200)
    )

    with pytest.raises(OutboundRequestDenied):
        await client.post_json(
            PUBLIC_DESTINATION.url,
            {"query": "x" * 1000},
            authorization=VALID_AUTH,
            max_request_bytes=100,
        )


@pytest.mark.asyncio
async def test_post_json_rejects_oversized_response():
    async def handler(request):
        return httpx.Response(
            200,
            content=b"x" * 2048,
        )

    client = make_client(handler, max_response_bytes=100)

    with pytest.raises(OutboundRequestDenied):
        await client.post_json(
            PUBLIC_DESTINATION.url,
            {"query": "test"},
            authorization=VALID_AUTH,
        )


@pytest.mark.asyncio
async def test_post_json_does_not_follow_redirects():
    async def handler(request):
        return httpx.Response(
            302,
            headers={"Location": "https://example.com/"},
        )

    client = make_client(handler)

    result = await client.post_json(
        PUBLIC_DESTINATION.url,
        {"query": "test"},
        authorization=VALID_AUTH,
    )

    assert result["status_code"] == 302


@pytest.mark.asyncio
async def test_post_json_does_not_expose_authorization():
    async def handler(request):
        return httpx.Response(200, json={"ok": True})

    client = make_client(handler)

    result = await client.post_json(
        PUBLIC_DESTINATION.url,
        {"query": "test"},
        authorization=VALID_AUTH,
    )

    assert VALID_AUTH not in str(result)


@pytest.mark.asyncio
async def test_post_json_rejects_compressed_response():
    async def handler(request):
        assert request.headers["accept-encoding"] == "identity"

        return httpx.Response(
            200,
            content=gzip.compress(b'{"message": "compressed"}'),
            headers={
                "Content-Encoding": "gzip",
            },
        )

    client = make_client(handler)

    with pytest.raises(
        OutboundRequestDenied,
        match="Compressed responses are not supported",
    ):
        await client.post_json(
            PUBLIC_DESTINATION.url,
            {"query": "test"},
            authorization=VALID_AUTH,
        )