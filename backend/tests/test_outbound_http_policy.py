
import pytest

from core.security.outbound_http import (
    OutboundHTTPPolicy,
    OutboundRequestDenied,
)


def public_resolver(hostname, port):
    return {"93.184.216.34"}


def test_accepts_public_https_destination():
    policy = OutboundHTTPPolicy(resolver=public_resolver)

    result = policy.validate("https://example.com/search?q=agentforge")

    assert result.hostname == "example.com"
    assert result.port == 443
    assert result.scheme == "https"
    assert result.resolved_addresses == ("93.184.216.34",)


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "http://localhost/",
        "http://127.0.0.1/",
        "http://10.0.0.1/",
        "http://192.168.1.1/",
        "http://169.254.169.254/",
        "http://[::1]/",
        "http://[fc00::1]/",
        "http://[fe80::1]/",
        "http://example.com:8080/",
        "http://user:password@example.com/",
    ],
)
def test_rejects_prohibited_destinations(url):
    policy = OutboundHTTPPolicy(resolver=public_resolver)

    with pytest.raises(OutboundRequestDenied):
        policy.validate(url)


def test_rejects_private_dns_resolution():
    policy = OutboundHTTPPolicy(
        resolver=lambda hostname, port: {"10.0.0.5"}
    )

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://internal.example.com")


def test_rejects_mixed_public_and_private_dns_answers():
    policy = OutboundHTTPPolicy(
        resolver=lambda hostname, port: {
            "93.184.216.34",
            "192.168.1.10",
        }
    )

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com")


def test_rejects_empty_dns_resolution():
    policy = OutboundHTTPPolicy(
        resolver=lambda hostname, port: set()
    )

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com")


def test_rejects_dns_resolution_failure():
    def failing_resolver(hostname, port):
        raise OSError("DNS unavailable")

    policy = OutboundHTTPPolicy(resolver=failing_resolver)

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com")


def test_rejects_malformed_url():
    policy = OutboundHTTPPolicy(resolver=public_resolver)

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com:invalid")


def test_rejects_oversized_url():
    policy = OutboundHTTPPolicy(resolver=public_resolver)

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com/" + "a" * 5000)


def test_rejects_invalid_dns_address():
    policy = OutboundHTTPPolicy(
        resolver=lambda hostname, port: {"not-an-ip"}
    )

    with pytest.raises(OutboundRequestDenied):
        policy.validate("https://example.com")


def test_normalizes_hostname_and_trailing_dot():
    policy = OutboundHTTPPolicy(resolver=public_resolver)

    result = policy.validate("https://EXAMPLE.COM./path")

    assert result.hostname == "example.com"
    assert result.url == "https://example.com/path"