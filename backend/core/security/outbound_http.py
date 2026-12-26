
"""Outbound HTTP destination validation.

This module validates URLs and resolved IP addresses before an
outbound connection is attempted. It is a policy layer, not a
complete network sandbox. Production connections must additionally
enforce destination-IP pinning or use a controlled egress proxy.
"""

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit


class OutboundRequestDenied(ValueError):
    """Raised when an outbound destination violates security policy."""


@dataclass(frozen=True)
class ValidatedDestination:
    url: str
    hostname: str
    port: int
    scheme: str
    resolved_addresses: tuple[str, ...]


class OutboundHTTPPolicy:
    ALLOWED_SCHEMES = frozenset({"http", "https"})
    ALLOWED_PORTS = frozenset({80, 443})

    def __init__(self, resolver=None):
        self.resolver = resolver or self._resolve

    @staticmethod
    def _resolve(hostname, port):
        results = socket.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM,
        )
        return {item[4][0] for item in results}

    @staticmethod
    def _is_public_address(value):
        try:
            address = ipaddress.ip_address(value)
        except ValueError:
            return False

        return (
            address.is_global
            and not address.is_private
            and not address.is_loopback
            and not address.is_link_local
            and not address.is_multicast
            and not address.is_reserved
            and not address.is_unspecified
        )

    def validate(self, url):
        if not isinstance(url, str) or not url.strip():
            raise OutboundRequestDenied("A valid URL is required")

        if len(url) > 4096:
            raise OutboundRequestDenied("URL exceeds the allowed length")

        try:
            parsed = urlsplit(url.strip())
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            raise OutboundRequestDenied("Malformed URL") from None

        scheme = parsed.scheme.lower()

        if scheme not in self.ALLOWED_SCHEMES:
            raise OutboundRequestDenied("URL scheme is not allowed")

        if not hostname:
            raise OutboundRequestDenied("URL hostname is required")

        if parsed.username is not None or parsed.password is not None:
            raise OutboundRequestDenied("URL credentials are not allowed")

        if parsed.fragment:
            raise OutboundRequestDenied("URL fragments are not allowed")

        hostname = hostname.rstrip(".").lower()

        if not hostname:
            raise OutboundRequestDenied("Invalid hostname")

        # Reject local and mDNS hostnames regardless of DNS response.
        if (
            hostname == "localhost"
            or hostname.endswith(".localhost")
            or hostname.endswith(".local")
        ):
            raise OutboundRequestDenied(
                "Local hostnames are not allowed"
            )

        effective_port = port or (443 if scheme == "https" else 80)

        if effective_port not in self.ALLOWED_PORTS:
            raise OutboundRequestDenied("Destination port is not allowed")

        # Reject IP literals unless they pass the public-address policy.
        try:
            literal = ipaddress.ip_address(hostname)
        except ValueError:
            literal = None

        if literal is not None:
            addresses = {str(literal)}
        else:
            try:
                addresses = self.resolver(hostname, effective_port)
            except (OSError, ValueError):
                raise OutboundRequestDenied(
                    "Destination hostname could not be resolved"
                ) from None

        if not addresses:
            raise OutboundRequestDenied("Destination has no valid addresses")

        normalized_addresses = set()

        for address in addresses:
            try:
                parsed_address = ipaddress.ip_address(address)
            except (ValueError, TypeError):
                raise OutboundRequestDenied(
                    "Destination returned an invalid IP address"
                ) from None

            if not self._is_public_address(str(parsed_address)):
                raise OutboundRequestDenied(
                    "Destination resolves to a prohibited IP address"
                )

            normalized_addresses.add(str(parsed_address))

        normalized_host = (
            f"[{hostname}]"
            if ":" in hostname
            else hostname
        )

        normalized_netloc = (
            normalized_host
            if effective_port == (443 if scheme == "https" else 80)
            else f"{normalized_host}:{effective_port}"
        )

        normalized_url = urlunsplit((
            scheme,
            normalized_netloc,
            parsed.path or "/",
            parsed.query,
            "",
        ))

        return ValidatedDestination(
            url=normalized_url,
            hostname=hostname,
            port=effective_port,
            scheme=scheme,
            resolved_addresses=tuple(sorted(normalized_addresses)),
        )
