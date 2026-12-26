
"""Authentication dependencies for protected API routes."""

from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security.token_service import TokenService
from database.models import RevokedAccessToken, User
from database.session import get_db


bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate an access token and return its active, non-revoked user."""

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required or token is invalid.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    payload = TokenService().decode_access_token(credentials.credentials)

    if payload is None:
        raise unauthorized

    try:
        user_id = UUID(payload["sub"])
        jti = payload["jti"]
    except (KeyError, TypeError, ValueError):
        raise unauthorized

    revoked = await db.scalar(
        select(RevokedAccessToken.id).where(
            RevokedAccessToken.jti == jti,
            RevokedAccessToken.user_id == user_id,
        )
    )

    if revoked is not None:
        raise unauthorized

    user = await db.scalar(
        select(User).where(User.id == user_id)
    )

    if user is None or not user.is_active:
        raise unauthorized

    return user
