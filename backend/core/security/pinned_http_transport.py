
"""Pinned-IP HTTP transport.

Connects only to the IP address approved by OutboundHTTPPolicy.
The original request hostname remains available to HTTPCore for TLS
certificate verification and SNI.
"""

import ssl

import httpcore
import httpx

from httpcore._backends.anyio import AnyIOBackend


class PinnedIPNetworkBackend(AnyIOBackend):
    """Network backend that pins TCP connections to one validated IP."""

    def __init__(self, expected_hostname: str, pinned_ip: str):
        super().__init__()
        self.expected_hostname = expected_hostname.rstrip(".").lower()
        self.pinned_ip = pinned_ip

    async def connect_tcp(
        self,
        host,
        port,
        timeout=None,
        local_address=None,
        socket_options=None,
    ):
        if isinstance(host, bytes):
            requested_host = host.decode("ascii").rstrip(".").lower()
        else:
            requested_host = str(host).rstrip(".").lower()

        if requested_host != self.expected_hostname:
            raise httpcore.ConnectError(
                "Connection hostname does not match validated destination"
            )

        # Connect directly to the validated IP without resolving the hostname.
        # HTTPCore retains the original request hostname for TLS SNI and
        # certificate verification.
        return await super().connect_tcp(
            host=self.pinned_ip,
            port=port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )


class PinnedIPHTTPTransport(httpx.AsyncHTTPTransport):
    """HTTPX transport restricted to one validated hostname and IP."""

    def __init__(
        self,
        hostname: str,
        pinned_ip: str,
        *,
        max_connections: int = 1,
    ):
        if not isinstance(hostname, str) or not hostname.strip():
            raise ValueError("hostname must be a non-empty string")

        if not isinstance(pinned_ip, str) or not pinned_ip.strip():
            raise ValueError("pinned_ip must be a non-empty string")

        if (
            isinstance(max_connections, bool)
            or not isinstance(max_connections, int)
            or max_connections < 1
        ):
            raise ValueError("max_connections must be a positive integer")

        backend = PinnedIPNetworkBackend(
            expected_hostname=hostname,
            pinned_ip=pinned_ip,
        )

        ssl_context = ssl.create_default_context()

        super().__init__(
            verify=ssl_context,
            trust_env=False,
            proxy=None,
            retries=0,
            limits=httpx.Limits(
                max_connections=max_connections,
                max_keepalive_connections=0,
            ),
        )

        # Use HTTPCore's supported network_backend injection point.
        # HTTPX's transport delegates requests and close operations to this pool.
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl_context,
            max_connections=max_connections,
            max_keepalive_connections=0,
            keepalive_expiry=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=backend,
        )
