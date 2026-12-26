
"""Central registry and factory for memory systems."""

from typing import Any, Dict
from uuid import UUID

from core.memory import MemoryType
from core.memory.postgres_memory_repository import (
    PostgresMemoryRepository,
)
from core.memory.user_scoped_memory import UserScopedMemory
from core.persistence import PersistenceManager


class MemoryManager:
    """Manages legacy memory and creates isolated user facades."""

    def __init__(self):
        self.memories: Dict[MemoryType, Any] = {}
        self.persistence = PersistenceManager()
        self.postgres_repository = PostgresMemoryRepository()

    def register_memory(
        self,
        memory_type: MemoryType,
        memory_instance,
    ):
        self.memories[memory_type] = memory_instance

    def get_memory(self, memory_type: MemoryType):
        memory = self.memories.get(memory_type)

        if memory is None:
            raise KeyError(
                f"Memory not registered: {memory_type}"
            )

        return memory

    def for_user(self, user_id: str | UUID) -> UserScopedMemory:
        """Create a memory facade isolated to one authenticated user."""
        return UserScopedMemory(
            user_id=UUID(str(user_id)),
            repository=self.postgres_repository,
        )

    async def store(
        self,
        memory_type: MemoryType,
        key: str,
        value,
    ):
        """Legacy, non-user-scoped interface."""
        memory = self.get_memory(memory_type)
        await memory.store(key, value)

        repository_key = f"{memory_type.value}:{key}"
        self.persistence.save(repository_key, value)

    async def retrieve(
        self,
        memory_type: MemoryType,
        key: str,
    ):
        """Legacy, non-user-scoped interface."""
        memory = self.get_memory(memory_type)
        value = await memory.retrieve(key)

        if value is not None:
            return value

        return self.persistence.get(
            f"{memory_type.value}:{key}"
        )

    async def clear(self, memory_type: MemoryType):
        memory = self.get_memory(memory_type)
        await memory.clear()

    def available_memories(self):
        return [
            memory.value
            for memory in self.memories.keys()
        ]

    async def restore_session(self):
        records = self.persistence.all()
        session = self.memories.get(MemoryType.SESSION)

        if session:
            for key, value in records.items():
                if key.startswith("session:"):
                    await session.store(
                        key.removeprefix("session:"),
                        value,
                    )

    async def restore_knowledge(self):
        records = self.persistence.all()
        memory = self.memories.get(MemoryType.KNOWLEDGE)

        if memory:
            for key, value in records.items():
                if key.startswith("knowledge:"):
                    await memory.store(
                        key.removeprefix("knowledge:"),
                        value,
                    )

    async def restore(self):
        await self.restore_session()
        await self.restore_knowledge()

    @property
    def persistence_status(self):
        return {
            "records": len(self.persistence.all())
        }
