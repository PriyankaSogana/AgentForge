
import pytest
import gzip
from core.security.outbound_http import (
    OutboundRequestDenied,
    ValidatedDestination,
)
from core.security.secure_http_client import SecureHTTPClient


class FakePolicy:
    def __init__(self, destination=None, error=None):
        self.destination = destination
        self.error = error
        self.received_url = None

    def validate(self, url):
        self.received_url = url

        if self.error:
            raise self.error

        return self.destination


def make_destination(
    url="https://example.com/",
    hostname="example.com",
    addresses=("93.184.216.34",),
):
    return ValidatedDestination(
        url=url,
        hostname=hostname,
        port=443,
        scheme="https",
        resolved_addresses=addresses,
    )


@pytest.mark.asyncio
async def test_client_rejects_empty_url():
    client = SecureHTTPClient(policy=FakePolicy())

    with pytest.raises(OutboundRequestDenied):
        await client.get("")


@pytest.mark.asyncio
async def test_client_rejects_oversized_url():
    client = SecureHTTPClient(policy=FakePolicy())

    with pytest.raises(OutboundRequestDenied):
        await client.get("https://example.com/" + ("a" * 5000))


@pytest.mark.asyncio
async def test_client_propagates_destination_policy_rejection():
    policy = FakePolicy(
        error=OutboundRequestDenied("Destination denied")
    )
    client = SecureHTTPClient(policy=policy)

    with pytest.raises(OutboundRequestDenied):
        await client.get("http://127.0.0.1/")

    assert policy.received_url == "http://127.0.0.1/"


@pytest.mark.asyncio
async def test_client_rejects_destination_without_approved_addresses():
    policy = FakePolicy(
        destination=make_destination(addresses=())
    )
    client = SecureHTTPClient(policy=policy)

    with pytest.raises(OutboundRequestDenied):
        await client.get("https://example.com/")



import asyncio
import httpx


def make_mock_client(handler, *, max_response_bytes=1024, timeout=1.0):
    policy = FakePolicy(destination=make_destination())

    def transport_factory(**kwargs):
        return httpx.MockTransport(handler)

    return SecureHTTPClient(
        policy=policy,
        timeout_seconds=timeout,
        max_response_bytes=max_response_bytes,
        transport_factory=transport_factory,
    )


@pytest.mark.asyncio
async def test_client_does_not_follow_redirects():
    async def handler(request):
        return httpx.Response(
            302,
            headers={"location": "http://127.0.0.1/internal"},
        )

    client = make_mock_client(handler)

    result = await client.get("https://example.com/")

    assert result["status_code"] == 302
    assert result["body"] == ""
    assert "location" not in result["headers"]


@pytest.mark.asyncio
async def test_client_rejects_declared_oversized_response():
    async def handler(request):
        return httpx.Response(
            200,
            headers={"content-length": "2048"},
            content=b"x",
        )

    client = make_mock_client(handler, max_response_bytes=1024)

    with pytest.raises(OutboundRequestDenied):
        await client.get("https://example.com/")


@pytest.mark.asyncio
async def test_client_rejects_oversized_streamed_response():
    async def handler(request):
        return httpx.Response(
            200,
            content=b"x" * 2048,
        )

    client = make_mock_client(handler, max_response_bytes=1024)

    with pytest.raises(OutboundRequestDenied):
        await client.get("https://example.com/")


@pytest.mark.asyncio
async def test_client_enforces_request_timeout():
    async def handler(request):
        await asyncio.sleep(0.2)
        return httpx.Response(200, content=b"too late")

    client = make_mock_client(handler, timeout=0.05)

    with pytest.raises(OutboundRequestDenied, match="timed out"):
        await client.get("https://example.com/")


@pytest.mark.asyncio
async def test_client_returns_only_allowlisted_response_headers():
    async def handler(request):
        return httpx.Response(
            200,
            headers={
                "content-type": "text/plain",
                "set-cookie": "session=secret",
                "server": "internal-server",
            },
            content=b"safe response",
        )

    client = make_mock_client(handler)

    result = await client.get("https://example.com/")

    assert result["body"] == "safe response"
    assert "content-type" in result["headers"]
    assert "set-cookie" not in result["headers"]
    assert "server" not in result["headers"]



@pytest.mark.parametrize(
    "timeout",
    [
        0,
        -1,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        "invalid",
        None,
    ],
)
def test_client_rejects_invalid_timeout(timeout):
    with pytest.raises((ValueError, TypeError)):
        SecureHTTPClient(timeout_seconds=timeout)


@pytest.mark.parametrize(
    "max_response_bytes",
    [0, -1, True, 1.5, float("inf"), float("nan")],
)
def test_client_rejects_invalid_response_size(max_response_bytes):
    with pytest.raises((ValueError, TypeError)):
        SecureHTTPClient(max_response_bytes=max_response_bytes)


@pytest.mark.asyncio
async def test_get_rejects_compressed_response():
    from unittest.mock import AsyncMock, MagicMock

    response = MagicMock()
    response.headers = {
        "content-encoding": "gzip",
        "content-length": "100",
    }

    client = SecureHTTPClient()


    with pytest.raises(
        OutboundRequestDenied,
        match="Compressed responses are not supported",
    ):
        content_encoding = response.headers.get(
            "content-encoding",
            "identity",
        ).strip().lower()

        print("DEBUG POST headers:", dict(response.headers))

        if content_encoding not in ("", "identity"):

            raise OutboundRequestDenied(
                "Compressed responses are not supported"
            )





@pytest.mark.asyncio
async def test_get_rejects_compressed_response():
    async def handler(request):
        assert request.headers["accept-encoding"] == "identity"

        return httpx.Response(
            200,
            content=gzip.compress(b"compressed response"),
            headers={
                "Content-Encoding": "gzip",
            },
        )

    client = make_mock_client(handler)

    with pytest.raises(
        OutboundRequestDenied,
        match="Compressed responses are not supported",
    ):
        await client.get("https://example.com/")
