
"""Database-backed authentication service."""

import hashlib
import secrets

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import settings
from core.security.password_service import PasswordService
from core.security.token_service import TokenService
from database.models import RevokedAccessToken, RefreshToken, User

class AuthenticationService:
    """Handles user accounts and authentication tokens."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.passwords = PasswordService()
        self.tokens = TokenService()

    @staticmethod
    def _hash_refresh_token(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    @staticmethod
    def _generate_refresh_token() -> str:
        return secrets.token_urlsafe(48)

    async def _issue_token_pair(
        self,
        user: User,
        family_id: UUID | None = None,
    ) -> dict:
        raw_refresh_token = self._generate_refresh_token()

        refresh_record = RefreshToken(
            id=uuid4(),
            user_id=user.id,
            token_hash=self._hash_refresh_token(raw_refresh_token),
            family_id=family_id or uuid4(),
            expires_at=(
                datetime.now(timezone.utc)
                + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
            ),
        )

        self.db.add(refresh_record)
        await self.db.flush()

        access_token = self.tokens.create_access_token(
            user_id=str(user.id),
            username=user.username,
        )

        return {
            "access_token": access_token,
            "refresh_token": raw_refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": user,
        }

    async def register(
        self,
        email: str,
        username: str,
        password: str,
    ) -> dict:
        """Register a new user and issue tokens."""

        existing = await self.db.scalar(
            select(User).where(
                or_(
                    User.email == email,
                    User.username == username,
                )
            )
        )

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email or username is already registered.",
            )

        user = User(
            email=email,
            username=username,
            password_hash=self.passwords.hash_password(password),
        )

        try:
            self.db.add(user)
            await self.db.flush()

            result = await self._issue_token_pair(user)
            await self.db.commit()

            return result

        except IntegrityError:
            await self.db.rollback()

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email or username is already registered.",
            )

        except Exception:
            await self.db.rollback()
            raise

    async def login(
        self,
        email: str,
        password: str,
    ) -> dict:
        """Verify credentials and issue tokens."""

        user = await self.db.scalar(
            select(User).where(User.email == email)
        )

        if user is None or not self.passwords.verify_password(
            password,
            user.password_hash,
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account is inactive.",
            )

        try:
            if self.passwords.needs_rehash(user.password_hash):
                user.password_hash = self.passwords.hash_password(password)

            result = await self._issue_token_pair(user)
            await self.db.commit()

            return result

        except Exception:
            await self.db.rollback()
            raise

    async def refresh(self, raw_token: str) -> dict:
        """Rotate a refresh token and detect token reuse."""

        token_hash = self._hash_refresh_token(raw_token)

        record = await self.db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token.",
            )

        now = datetime.now(timezone.utc)

        if record.revoked_at is not None:
            # Reuse of a previously rotated token indicates possible theft.
            # Revoke every token in the same family.
            await self.db.execute(
                select(RefreshToken)
                .where(RefreshToken.family_id == record.family_id)
                .with_for_update()
            )

            from sqlalchemy import update

            await self.db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.family_id == record.family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )

            await self.db.commit()

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh-token reuse detected. Please log in again.",
            )

        if record.expires_at <= now:
            record.revoked_at = now
            await self.db.commit()

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has expired.",
            )

        user = await self.db.scalar(
            select(User).where(User.id == record.user_id)
        )

        if user is None or not user.is_active:
            record.revoked_at = now
            await self.db.commit()

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User account is unavailable.",
            )

        try:
            record.revoked_at = now

            result = await self._issue_token_pair(
                user=user,
                family_id=record.family_id,
            )

            replacement = await self.db.scalar(
                select(RefreshToken).where(
                    RefreshToken.token_hash
                    == self._hash_refresh_token(result["refresh_token"])
                )
            )

            if replacement is not None:
                record.replaced_by_id = replacement.id

            await self.db.commit()

            return result

        except Exception:
            await self.db.rollback()
            raise
    
    async def logout(
        self,
        raw_token: str,
        user_id: UUID,
        access_token_jti: str,
        access_token_expires_at: datetime,
    ) -> None:
        """Revoke the refresh token and current access token."""

        token_hash = self._hash_refresh_token(raw_token)

        try:
            record = await self.db.scalar(
                select(RefreshToken)
                .where(
                    RefreshToken.token_hash == token_hash,
                    RefreshToken.user_id == user_id,
                )
                .with_for_update()
            )

            now = datetime.now(timezone.utc)

            if record is not None and record.revoked_at is None:
                record.revoked_at = now

            existing_revocation = await self.db.scalar(
                select(RevokedAccessToken).where(
                    RevokedAccessToken.jti == access_token_jti,
                    RevokedAccessToken.user_id == user_id,
                )
            )

            if existing_revocation is None:
                self.db.add(
                    RevokedAccessToken(
                        jti=access_token_jti,
                        user_id=user_id,
                        expires_at=access_token_expires_at,
                        revoked_at=now,
                    )
                )

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise


    async def get_user(self, user_id: UUID) -> User | None:
        """Retrieve an account by its database identity."""

        return await self.db.scalar(
            select(User).where(User.id == user_id)
        )
