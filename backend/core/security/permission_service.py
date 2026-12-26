
"""Database-backed, user-scoped permission service."""

import logging
from uuid import UUID

from sqlalchemy import select, update, func
from sqlalchemy.dialects.postgresql import insert

from database.models import UserPermission


logger = logging.getLogger(__name__)


class PermissionService:
    """Manages explicit permissions for individual users."""

    def __init__(self, session_factory):
        if session_factory is None:
            raise ValueError("A database session factory is required")

        self.session_factory = session_factory

    @staticmethod
    def _normalize_user_id(user_id) -> UUID:
        if isinstance(user_id, UUID):
            return user_id

        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("A valid user ID is required")

        return UUID(user_id)

    @staticmethod
    def _validate_permission(permission: str) -> str:
        if (
            not isinstance(permission, str)
            or not permission.strip()
            or len(permission) > 100
        ):
            raise ValueError("Invalid permission name")

        return permission.strip()

    async def has_permission(
        self,
        user_id,
        permission: str,
    ) -> bool:
        """
        Return True only when an explicit active grant exists.

        Invalid user IDs and database failures fail closed.
        """

        try:
            normalized_user_id = self._normalize_user_id(user_id)
            normalized_permission = self._validate_permission(permission)

            async with self.session_factory() as session:
                result = await session.execute(
                    select(UserPermission.granted).where(
                        UserPermission.user_id == normalized_user_id,
                        UserPermission.permission == normalized_permission,
                    )
                )

                granted = result.scalar_one_or_none()

                return granted is True

        except Exception:
            logger.exception(
                "Permission check failed; denying access"
            )
            return False

    async def grant_permission(
        self,
        user_id,
        permission: str,
    ) -> None:
        """Create or reactivate an explicit permission grant."""

        normalized_user_id = self._normalize_user_id(user_id)
        normalized_permission = self._validate_permission(permission)

        statement = insert(UserPermission).values(
            user_id=normalized_user_id,
            permission=normalized_permission,
            granted=True,
        )

        statement = statement.on_conflict_do_update(
            constraint="uq_user_permissions_user_permission",
            set_={
                "granted": True,
                "updated_at": func.now(),
            },
        )

        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(statement)

    async def revoke_permission(
        self,
        user_id,
        permission: str,
    ) -> bool:
        """
        Revoke an existing permission.

        Returns False if no permission record exists.
        """

        normalized_user_id = self._normalize_user_id(user_id)
        normalized_permission = self._validate_permission(permission)

        statement = (
            update(UserPermission)
            .where(
                UserPermission.user_id == normalized_user_id,
                UserPermission.permission == normalized_permission,
                UserPermission.granted.is_(True),
            )
            .values(
                granted=False,
                updated_at=func.now(),
            )
        )

        async with self.session_factory() as session:
            async with session.begin():
                result = await session.execute(statement)

                return result.rowcount > 0

    async def get_user_permissions(self, user_id) -> list[str]:
        """Return currently granted permission names for one user."""

        normalized_user_id = self._normalize_user_id(user_id)

        async with self.session_factory() as session:
            result = await session.execute(
                select(UserPermission.permission).where(
                    UserPermission.user_id == normalized_user_id,
                    UserPermission.granted.is_(True),
                )
            )

            return list(result.scalars().all())
