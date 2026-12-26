
"""Authentication API endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.dependencies import get_current_user
from api.auth.schemas import (
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from api.auth.service import AuthenticationService
from database.models import User
from database.session import get_db, AsyncSessionLocal
from core.security.permission_service import PermissionService
from core.security.permissions import Permissions
from pydantic import BaseModel
from datetime import datetime, timezone

from fastapi import HTTPException
from core.security.token_service import TokenService
from fastapi.security import HTTPAuthorizationCredentials
from api.auth.dependencies import bearer_scheme

router = APIRouter(tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    request: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthenticationService(db)

    return await service.register(
        email=request.email,
        username=request.username,
        password=request.password,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthenticationService(db)

    return await service.login(
        email=request.email,
        password=request.password,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    request: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthenticationService(db)
    return await service.refresh(request.refresh_token)



@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: LogoutRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = TokenService().decode_access_token(credentials.credentials)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )

    try:
        expires_at = datetime.fromtimestamp(
            payload["exp"],
            tz=timezone.utc,
        )
        access_token_jti = payload["jti"]
    except (KeyError, TypeError, ValueError, OverflowError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid access token.",
        )

    service = AuthenticationService(db)

    await service.logout(
        raw_token=request.refresh_token,
        user_id=current_user.id,
        access_token_jti=access_token_jti,
        access_token_expires_at=expires_at,
    )

    return {"message": "Logged out successfully."}



@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user


class InternetAccessRequest(BaseModel):
    enabled: bool


@router.get("/permissions")
async def get_my_permissions(
    current_user: User = Depends(get_current_user),
):
    """Return the limited set of self-service capability grants."""
    service = PermissionService(session_factory=AsyncSessionLocal)
    permissions = await service.get_user_permissions(current_user.id)
    return {"internet_access": Permissions.INTERNET_ACCESS in permissions}


@router.put("/permissions/internet-access")
async def set_internet_access(
    request: InternetAccessRequest,
    current_user: User = Depends(get_current_user),
):
    """Allow a user to opt in/out of the fixed web-search capability.

    This endpoint cannot grant administrative, filesystem, code-execution,
    or arbitrary tool permissions.
    """
    service = PermissionService(session_factory=AsyncSessionLocal)
    if request.enabled:
        await service.grant_permission(
            current_user.id, Permissions.INTERNET_ACCESS
        )
    else:
        await service.revoke_permission(
            current_user.id, Permissions.INTERNET_ACCESS
        )
    return {"internet_access": request.enabled}
