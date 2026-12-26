
"""Memory facade bound to one authenticated user."""

from uuid import UUID

from core.memory.memory_types import MemoryType
from core.memory.working_memory import WorkingMemory
from core.memory.postgres_memory_repository import (
    PostgresMemoryRepository,
)


class UserScopedMemory:
    """
    Memory interface for one user.

    Working memory is local to this facade.
    Persistent memory is always filtered by user UUID.
    """

    def __init__(
        self,
        user_id: UUID,
        repository: PostgresMemoryRepository,
    ):
        self.user_id = UUID(str(user_id))
        self.repository = repository
        self.working_memory = WorkingMemory()

    @staticmethod
    def _scope(memory_type: MemoryType) -> str:
        if memory_type == MemoryType.SESSION:
            return "session"

        if memory_type in (
            MemoryType.LONG_TERM,
            MemoryType.KNOWLEDGE,
        ):
            return "user"

        raise ValueError(
            f"Unsupported persistent memory type: {memory_type}"
        )

    async def store(
        self,
        memory_type: MemoryType,
        key: str,
        value,
    ):
        if memory_type == MemoryType.WORKING:
            await self.working_memory.store(key, value)
            return

        scope = self._scope(memory_type)

        await self.repository.store(
            user_id=self.user_id,
            memory_type=memory_type.value,
            key=key,
            value=value,
            scope=scope,
        )

    async def retrieve(
        self,
        memory_type: MemoryType,
        key: str,
    ):
        if memory_type == MemoryType.WORKING:
            return await self.working_memory.retrieve(key)

        scope = self._scope(memory_type)

        return await self.repository.retrieve(
            user_id=self.user_id,
            memory_type=memory_type.value,
            key=key,
            scope=scope,
        )

    async def delete(
        self,
        memory_type: MemoryType,
        key: str,
    ):
        if memory_type == MemoryType.WORKING:
            await self.working_memory.delete(key)
            return

        await self.repository.delete(
            user_id=self.user_id,
            memory_type=memory_type.value,
            key=key,
            scope=self._scope(memory_type),
        )

    async def clear(self, memory_type: MemoryType):
        if memory_type == MemoryType.WORKING:
            await self.working_memory.clear()
            return

        await self.repository.clear(
            user_id=self.user_id,
            memory_type=memory_type.value,
            scope=self._scope(memory_type),
        )

    def get_memory(self, memory_type: MemoryType):
        if memory_type == MemoryType.WORKING:
            return self.working_memory

        raise RuntimeError(
            "Persistent memory operations must use the "
            "asynchronous user-scoped facade."
        )
