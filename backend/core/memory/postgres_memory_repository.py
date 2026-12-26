
"""Asynchronous PostgreSQL persistence for user-scoped memory."""
"""Asynchronous PostgreSQL persistence for user-scoped memory."""

from uuid import UUID
import json

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

from database.models import MemoryRecord
from database.session import AsyncSessionLocal

class PostgresMemoryRepository:
    """Persists memory records with explicit ownership and scope."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ):
        self.session_factory = session_factory or AsyncSessionLocal

    async def store(
        self,
        user_id: UUID,
        memory_type: str,
        key: str,
        value,
        scope: str,
        scope_id: str | None = None,
    ) -> None:
        if not key or len(key) > 512:
            raise ValueError("Memory key must contain 1-512 characters.")

        if scope == "system":
            raise ValueError(
                "User memory repository cannot write system-scoped records."
            )

        # Ensure JSONB receives JSON-compatible data.
        json_value = json.loads(json.dumps(value, default=str))

        lock_key = (
            f"{user_id}:{memory_type}:{key}:{scope}:{scope_id or ''}"
        )

        async with self.session_factory() as session:
            async with session.begin():
                # Serialize writes to the same logical memory key.
                await session.execute(
                    text(
                        "SELECT pg_advisory_xact_lock("
                        "hashtextextended(:lock_key, 0))"
                    ),
                    {"lock_key": lock_key},
                )

                statement = select(MemoryRecord).where(
                    MemoryRecord.user_id == user_id,
                    MemoryRecord.memory_type == memory_type,
                    MemoryRecord.memory_key == key,
                    MemoryRecord.scope == scope,
                    MemoryRecord.scope_id == scope_id,
                )

                record = (
                    await session.execute(statement)
                ).scalar_one_or_none()

                if record is None:
                    record = MemoryRecord(
                        user_id=user_id,
                        memory_type=memory_type,
                        memory_key=key,
                        value=json_value,
                        scope=scope,
                        scope_id=scope_id,
                    )
                    session.add(record)
                else:
                    record.value = json_value

    async def retrieve(
        self,
        user_id: UUID,
        memory_type: str,
        key: str,
        scope: str,
        scope_id: str | None = None,
    ):
        async with self.session_factory() as session:
            statement = select(MemoryRecord.value).where(
                MemoryRecord.user_id == user_id,
                MemoryRecord.memory_type == memory_type,
                MemoryRecord.memory_key == key,
                MemoryRecord.scope == scope,
                MemoryRecord.scope_id == scope_id,
            )

            result = await session.execute(statement)
            return result.scalar_one_or_none()

    async def delete(
        self,
        user_id: UUID,
        memory_type: str,
        key: str,
        scope: str,
        scope_id: str | None = None,
    ) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    delete(MemoryRecord).where(
                        MemoryRecord.user_id == user_id,
                        MemoryRecord.memory_type == memory_type,
                        MemoryRecord.memory_key == key,
                        MemoryRecord.scope == scope,
                        MemoryRecord.scope_id == scope_id,
                    )
                )

    async def clear(
        self,
        user_id: UUID,
        memory_type: str,
        scope: str,
    ) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    delete(MemoryRecord).where(
                        MemoryRecord.user_id == user_id,
                        MemoryRecord.memory_type == memory_type,
                        MemoryRecord.scope == scope,
                    )
                )

    async def count(self, user_id: UUID) -> int:
        async with self.session_factory() as session:
            from sqlalchemy import func

            result = await session.execute(
                select(func.count(MemoryRecord.id)).where(
                    MemoryRecord.user_id == user_id
                )
            )
            return int(result.scalar_one())
