
"""Authentication manager for validating access tokens and creating user contexts."""

from core.security.auth_models import UserContext
from core.security.token_service import TokenService


class AuthenticationManager:
    """Validates JWT access tokens and derives non-privileged user contexts."""

    def __init__(self) -> None:
        self.tokens = TokenService()

    def authenticate(self, token: str) -> UserContext | None:
        """Return a user context only when the supplied access token is valid."""

        payload = self.tokens.decode_access_token(token)

        if payload is None:
            return None

        user_id = payload.get("sub")
        username = payload.get("username")

        if not user_id or not username:
            return None

        return UserContext(
            user_id=str(user_id),
            username=str(username),
            roles=[],
            permissions=[],
            authenticated=True,
        )
