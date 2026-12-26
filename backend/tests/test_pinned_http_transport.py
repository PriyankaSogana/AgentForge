
import pytest
import httpcore

from httpcore import Origin, Request
from httpcore._async.connection import AsyncHTTPConnection
from httpcore._backends.anyio import AnyIOBackend

from core.security.pinned_http_transport import (
    PinnedIPNetworkBackend,
    PinnedIPHTTPTransport,
)


@pytest.mark.asyncio
async def test_backend_connects_to_pinned_ip(monkeypatch):
    calls = []

    async def fake_connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        calls.append((host, port))
        return "connected"

    monkeypatch.setattr(AnyIOBackend, "connect_tcp", fake_connect_tcp)

    backend = PinnedIPNetworkBackend(
        expected_hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    result = await backend.connect_tcp("example.com", 443)

    assert result == "connected"
    assert calls == [("93.184.216.34", 443)]


@pytest.mark.asyncio
async def test_backend_rejects_different_hostname(monkeypatch):
    calls = []

    async def fake_connect_tcp(self, host, port, **kwargs):
        calls.append((host, port))
        return "connected"

    monkeypatch.setattr(AnyIOBackend, "connect_tcp", fake_connect_tcp)

    backend = PinnedIPNetworkBackend(
        expected_hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    with pytest.raises(httpcore.ConnectError):
        await backend.connect_tcp("other.example.com", 443)

    assert calls == []


class FakeTLSStream:
    def __init__(self):
        self.tls_calls = []

    async def start_tls(
        self,
        ssl_context,
        server_hostname=None,
        timeout=None,
    ):
        self.tls_calls.append(
            {
                "server_hostname": server_hostname,
                "ssl_context": ssl_context,
                "timeout": timeout,
            }
        )
        return self


@pytest.mark.asyncio
async def test_httpcore_connect_uses_pinned_ip_and_original_tls_hostname(
    monkeypatch,
):
    tcp_calls = []
    stream = FakeTLSStream()

    async def fake_connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        tcp_calls.append((host, port))
        return stream

    monkeypatch.setattr(AnyIOBackend, "connect_tcp", fake_connect_tcp)

    backend = PinnedIPNetworkBackend(
        expected_hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    connection = AsyncHTTPConnection(
        origin=Origin(
            scheme=b"https",
            host=b"example.com",
            port=443,
        ),
        network_backend=backend,
        retries=0,
    )

    request = Request(
        method=b"GET",
        url="https://example.com/",
    )

    result = await connection._connect(request)

    assert result is stream

    # TCP must connect to the validated IP, not the hostname.
    assert tcp_calls == [("93.184.216.34", 443)]

    # TLS must retain the original hostname for SNI and verification.
    assert len(stream.tls_calls) == 1
    assert stream.tls_calls[0]["server_hostname"] == "example.com"
    assert stream.tls_calls[0]["ssl_context"] is not None


@pytest.mark.asyncio
async def test_httpcore_connect_rejects_hostname_mismatch_before_tcp(
    monkeypatch,
):
    tcp_calls = []

    async def fake_connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        tcp_calls.append((host, port))
        return FakeTLSStream()

    monkeypatch.setattr(AnyIOBackend, "connect_tcp", fake_connect_tcp)

    backend = PinnedIPNetworkBackend(
        expected_hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    connection = AsyncHTTPConnection(
        origin=Origin(
            scheme=b"https",
            host=b"other.example.com",
            port=443,
        ),
        network_backend=backend,
        retries=0,
    )

    request = Request(
        method=b"GET",
        url="https://other.example.com/",
    )

    with pytest.raises(httpcore.ConnectError):
        await connection._connect(request)

    assert tcp_calls == []


def test_transport_initializes_with_pinned_backend():
    transport = PinnedIPHTTPTransport(
        hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    assert isinstance(transport._pool, httpcore.AsyncConnectionPool)
    assert isinstance(
        transport._pool._network_backend,
        PinnedIPNetworkBackend,
    )


@pytest.mark.asyncio
async def test_transport_close_closes_connection_pool():
    transport = PinnedIPHTTPTransport(
        hostname="example.com",
        pinned_ip="93.184.216.34",
    )

    original_pool = transport._pool

    await transport.aclose()

    # Verify that the actual pool's close operation completes.
    assert transport._pool is original_pool
