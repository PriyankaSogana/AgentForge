"""
JWT access-token creation and validation.
"""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt.exceptions import InvalidTokenError

from config.settings import settings


class TokenService:
    """Creates and validates signed JWT access tokens."""

    def __init__(self) -> None:
        self.secret = settings.JWT_SECRET
        self.algorithm = settings.JWT_ALGORITHM
        self.issuer = settings.JWT_ISSUER
        self.audience = settings.JWT_AUDIENCE
        self.expiry_minutes = settings.ACCESS_TOKEN_EXPIRE_MINUTES

        if self.algorithm != "HS256":
            raise ValueError("Only HS256 is supported by this token service.")

        if not self.secret or self.secret == "CHANGE_ME":
            raise ValueError("A valid JWT_SECRET must be configured.")

        if len(self.secret) < 32:
            raise ValueError("JWT_SECRET must contain at least 32 characters.")

        if self.expiry_minutes <= 0:
            raise ValueError("Access-token expiry must be positive.")

    def create_access_token(
        self,
        user_id: str,
        username: str,
    ) -> str:
        """Create a signed JWT access token."""

        if not user_id or not username:
            raise ValueError("User ID and username are required.")

        now = datetime.now(timezone.utc)

        payload = {
            "sub": str(user_id),
            "username": username,
            "type": "access",
            "jti": str(uuid4()),
            "iss": self.issuer,
            "aud": self.audience,
            "iat": now,
            "exp": now + timedelta(minutes=self.expiry_minutes),
        }

        return jwt.encode(
            payload,
            self.secret,
            algorithm=self.algorithm,
        )

    def decode_access_token(self, token: str) -> dict | None:
        """Validate and decode an access token."""

        if not isinstance(token, str) or not token:
            return None

        try:
            payload = jwt.decode(
                token,
                self.secret,
                algorithms=[self.algorithm],
                issuer=self.issuer,
                audience=self.audience,
                options={
                    "require": [
                        "sub",
                        "username",
                        "type",
                        "jti",
                        "iss",
                        "aud",
                        "iat",
                        "exp",
                    ],
                },
            )

            if payload.get("type") != "access":
                return None

            return payload

        except (InvalidTokenError, TypeError, ValueError):
            return None

    def validate(self, token: str) -> bool:
        """Return whether a token is a valid access token."""

        return self.decode_access_token(token) is not None
