from datetime import datetime, timedelta, timezone

import jwt
import pytest

from config.settings import Settings
from core.security.token_service import TokenService


@pytest.fixture
def token_service(monkeypatch):
    test_settings = Settings(
        JWT_SECRET="test-secret-key-with-at-least-32-characters",
        JWT_ALGORITHM="HS256",
        JWT_ISSUER="agentforge",
        JWT_AUDIENCE="agentforge-api",
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
    )

    monkeypatch.setattr(
        "core.security.token_service.settings",
        test_settings,
    )

    return TokenService()


def test_create_access_token(token_service):
    token = token_service.create_access_token(
        user_id="user-123",
        username="developer",
    )

    assert isinstance(token, str)
    assert token_service.validate(token)


def test_access_token_contains_expected_claims(token_service):
    token = token_service.create_access_token(
        user_id="user-123",
        username="developer",
    )

    payload = token_service.decode_access_token(token)

    assert payload is not None
    assert payload["sub"] == "user-123"
    assert payload["username"] == "developer"
    assert payload["type"] == "access"
    assert payload["iss"] == "agentforge"
    assert payload["aud"] == "agentforge-api"
    assert payload["jti"]


def test_invalid_signature_rejected(token_service):
    token = token_service.create_access_token(
        user_id="user-123",
        username="developer",
    )

    tampered_token = jwt.encode(
        {
            "sub": "attacker",
            "username": "attacker",
            "type": "access",
            "jti": "fake",
            "iss": "agentforge",
            "aud": "agentforge-api",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
        },
        "different-secret-key-with-at-least-32-characters",
        algorithm="HS256",
    )

    assert token != tampered_token
    assert not token_service.validate(tampered_token)


def test_expired_token_rejected(token_service):
    now = datetime.now(timezone.utc)

    expired_token = jwt.encode(
        {
            "sub": "user-123",
            "username": "developer",
            "type": "access",
            "jti": "expired-token",
            "iss": "agentforge",
            "aud": "agentforge-api",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        token_service.secret,
        algorithm="HS256",
    )

    assert not token_service.validate(expired_token)


def test_invalid_token_rejected(token_service):
    assert not token_service.validate("invalid-token")
    assert not token_service.validate("")
    assert not token_service.validate(None)


def test_refresh_type_token_rejected(token_service):
    now = datetime.now(timezone.utc)

    refresh_type_token = jwt.encode(
        {
            "sub": "user-123",
            "username": "developer",
            "type": "refresh",
            "jti": "refresh-token",
            "iss": "agentforge",
            "aud": "agentforge-api",
            "iat": now,
            "exp": now + timedelta(minutes=15),
        },
        token_service.secret,
        algorithm="HS256",
    )

    assert not token_service.validate(refresh_type_token)


def test_missing_user_id_rejected(token_service):
    with pytest.raises(ValueError):
        token_service.create_access_token(
            user_id="",
            username="developer",
        )


def test_weak_secret_rejected(monkeypatch):
    test_settings = Settings(
        JWT_SECRET="short",
        JWT_ALGORITHM="HS256",
    )

    monkeypatch.setattr(
        "core.security.token_service.settings",
        test_settings,
    )

    with pytest.raises(ValueError):
        TokenService()
