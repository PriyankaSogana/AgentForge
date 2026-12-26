
"""Bounded outbound HTTP client using destination validation and IP pinning."""

import asyncio
from typing import Any

import httpx
from collections.abc import Callable
from core.security.outbound_http import (
    OutboundHTTPPolicy,
    OutboundRequestDenied,
)
from core.security.pinned_http_transport import PinnedIPHTTPTransport
import math
from numbers import Real

class SecureHTTPClient:
    """Per-request HTTP client with SSRF protections and bounded responses."""

    MAX_RESPONSE_BYTES = 2 * 1024 * 1024
    MAX_URL_LENGTH = 4096
    REQUEST_TIMEOUT_SECONDS = 10.0

    SAFE_RESPONSE_HEADERS = {
        "content-type",
        "content-length",
        "date",
        "last-modified",
        "etag",
    }

    
    def __init__(
        self,
        policy: OutboundHTTPPolicy | None = None,
        *,
        timeout_seconds: float = REQUEST_TIMEOUT_SECONDS,
        max_response_bytes: int = MAX_RESPONSE_BYTES,
        transport_factory: Callable[..., httpx.AsyncBaseTransport] | None = None,
    ):
        # Reject booleans, strings, None, NaN and infinite timeout values.
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, Real)
            or not math.isfinite(timeout_seconds)
            or timeout_seconds <= 0
        ):
            raise ValueError("timeout_seconds must be a finite positive number")

        # Response size must be a strictly positive integer.
        if (
            isinstance(max_response_bytes, bool)
            or not isinstance(max_response_bytes, int)
            or max_response_bytes <= 0
        ):
            raise ValueError("max_response_bytes must be a positive integer")

        self.policy = policy or OutboundHTTPPolicy()
        self.timeout_seconds = float(timeout_seconds)
        self.max_response_bytes = max_response_bytes
        self.transport_factory = transport_factory or PinnedIPHTTPTransport


    async def get(self, url: str) -> dict[str, Any]:
        """Perform a bounded GET request to a validated public destination."""

        if not isinstance(url, str) or not url.strip():
            raise OutboundRequestDenied("A valid URL is required")

        if len(url) > self.MAX_URL_LENGTH:
            raise OutboundRequestDenied("URL exceeds the allowed length")

        # DNS resolution and policy validation may block; keep it off the
        # application's event loop.
        destination = await asyncio.to_thread(
            self.policy.validate,
            url.strip(),
        )

        if not destination.resolved_addresses:
            raise OutboundRequestDenied(
                "Destination did not resolve to an approved IP address"
            )

        last_connection_error: Exception | None = None

        # Every attempt is pinned to one of the addresses approved by policy.
        # No attempt reconnects by hostname or performs a second DNS lookup.
        for pinned_ip in destination.resolved_addresses:
            transport = self.transport_factory(
                hostname=destination.hostname,
                pinned_ip=pinned_ip,
                max_connections=1,
            )

            timeout = httpx.Timeout(self.timeout_seconds)

            try:
                async with httpx.AsyncClient(
                    transport=transport,
                    timeout=timeout,
                    follow_redirects=False,
                    trust_env=False,
                    headers={
                        "User-Agent": "AgentForge-SecureHTTP/1.0",
                        "Accept": "text/plain, application/json, text/html, */*",
                        "Accept-Encoding": "identity",
                    },
                ) as client:
                    async with asyncio.timeout(self.timeout_seconds):
                        async with client.stream(
                            "GET",
                            destination.url,
                        ) as response:

                            content_encoding = response.headers.get(
                                "content-encoding",
                                "identity",
                            ).strip().lower()

                            if content_encoding not in ("", "identity"):
                                raise OutboundRequestDenied(
                                    "Compressed responses are not supported"
                                )
                            content_length = response.headers.get(
                                "content-length"
                            )

                            if content_length is not None:
                                try:
                                    declared_size = int(content_length)
                                except (TypeError, ValueError):
                                    raise OutboundRequestDenied(
                                        "Invalid response content length"
                                    ) from None

                                if declared_size < 0:
                                    raise OutboundRequestDenied(
                                        "Invalid response content length"
                                    )

                                if declared_size > self.max_response_bytes:
                                    raise OutboundRequestDenied(
                                        "Response exceeds the allowed size"
                                    )

                            body = bytearray()

                            async for chunk in response.aiter_bytes():
                                body.extend(chunk)

                                if len(body) > self.max_response_bytes:
                                    raise OutboundRequestDenied(
                                        "Response exceeds the allowed size"
                                    )

                            safe_headers = {
                                name: value
                                for name, value in response.headers.items()
                                if name.lower() in self.SAFE_RESPONSE_HEADERS
                            }

                            return {
                                "destination_host": destination.hostname,
                                "status_code": response.status_code,
                                "headers": safe_headers,
                                "body": bytes(body).decode(
                                    "utf-8",
                                    errors="replace",
                                ),
                                "bytes_received": len(body),
                            }

            except OutboundRequestDenied:
                raise
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                last_connection_error = exc
                continue
            except TimeoutError:
                raise OutboundRequestDenied(
                    "Outbound request timed out"
                ) from None
            except httpx.TimeoutException:
                raise OutboundRequestDenied(
                    "Outbound request timed out"
                ) from None
            except httpx.HTTPError:
                raise OutboundRequestDenied(
                    "Outbound HTTP request failed"
                ) from None

        # Do not expose internal socket, DNS, or network exception details.
        raise OutboundRequestDenied(
            "Could not connect to an approved destination address"
        ) from last_connection_error

    
    async def post_json(
        self,
        url: str,
        payload: dict[str, Any],
        *,
        authorization: str,
        max_request_bytes: int = 64 * 1024,
    ) -> dict[str, Any]:
        """Perform a bounded JSON POST to a validated, IP-pinned destination."""

        import json

        if not isinstance(url, str) or not url.strip():
            raise OutboundRequestDenied("A valid URL is required")

        if len(url) > self.MAX_URL_LENGTH:
            raise OutboundRequestDenied("URL exceeds the allowed length")

        if not isinstance(payload, dict):
            raise OutboundRequestDenied("A JSON object payload is required")

        if (
            not isinstance(max_request_bytes, int)
            or isinstance(max_request_bytes, bool)
            or max_request_bytes <= 0
        ):
            raise OutboundRequestDenied("Invalid request size limit")

        if (
            not isinstance(authorization, str)
            or not authorization.startswith("Bearer ")
            or "\r" in authorization
            or "\n" in authorization
            or len(authorization) > 4096
        ):
            raise OutboundRequestDenied("Valid bearer authorization is required")

        try:
            request_body = json.dumps(
                payload,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise OutboundRequestDenied("Invalid JSON request payload") from None

        if len(request_body) > max_request_bytes:
            raise OutboundRequestDenied("Request exceeds the allowed size")

        destination = await asyncio.to_thread(
            self.policy.validate,
            url.strip(),
        )

        if not destination.resolved_addresses:
            raise OutboundRequestDenied(
                "Destination did not resolve to an approved IP address"
            )

        last_connection_error: Exception | None = None

        for pinned_ip in destination.resolved_addresses:
            transport = self.transport_factory(
                hostname=destination.hostname,
                pinned_ip=pinned_ip,
                max_connections=1,
            )

            try:
                async with httpx.AsyncClient(
                    transport=transport,
                    timeout=httpx.Timeout(self.timeout_seconds),
                    follow_redirects=False,
                    trust_env=False,
                    headers={
                        "User-Agent": "AgentForge-SecureHTTP/1.0",
                        "Accept": "application/json",
                    },
                ) as client:
                    async with asyncio.timeout(self.timeout_seconds):
                        async with client.stream(
                            "POST",
                            destination.url,
                            content=request_body,
                            headers={
                                "Content-Type": "application/json",
                                "Authorization": authorization,
                                "Accept-Encoding": "identity",
                            },
                        ) as response:

                            content_encoding = response.headers.get(
                                "content-encoding",
                                "identity",
                            ).strip().lower()

                            if content_encoding not in ("", "identity"):
                                raise OutboundRequestDenied(
                                    "Compressed responses are not supported"
                                )

                            content_length = response.headers.get("content-length")

                            if content_length is not None:
                                try:
                                    declared_size = int(content_length)
                                except (TypeError, ValueError):
                                    raise OutboundRequestDenied(
                                        "Invalid response content length"
                                    ) from None

                                if (
                                    declared_size < 0
                                    or declared_size > self.max_response_bytes
                                ):
                                    raise OutboundRequestDenied(
                                        "Response exceeds the allowed size"
                                    )

                            body = bytearray()

                            async for chunk in response.aiter_bytes():
                                body.extend(chunk)

                                if len(body) > self.max_response_bytes:
                                    raise OutboundRequestDenied(
                                        "Response exceeds the allowed size"
                                    )

                            safe_headers = {
                                name: value
                                for name, value in response.headers.items()
                                if name.lower() in self.SAFE_RESPONSE_HEADERS
                            }

                            return {
                                "destination_host": destination.hostname,
                                "status_code": response.status_code,
                                "headers": safe_headers,
                                "body": bytes(body).decode(
                                    "utf-8",
                                    errors="replace",
                                ),
                                "bytes_received": len(body),
                            }

            except OutboundRequestDenied:
                raise
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                last_connection_error = exc
                continue
            except (TimeoutError, httpx.TimeoutException):
                raise OutboundRequestDenied(
                    "Outbound request timed out"
                ) from None
            except httpx.HTTPError:
                raise OutboundRequestDenied(
                    "Outbound HTTP request failed"
                ) from None

        raise OutboundRequestDenied(
            "Could not connect to an approved destination address"
        ) from last_connection_error

