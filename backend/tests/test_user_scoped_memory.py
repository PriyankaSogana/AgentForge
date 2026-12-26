
"""PostgreSQL integration tests for user-scoped memory."""

import asyncio
from uuid import uuid4

import pytest
import pytest_asyncio

from sqlalchemy import func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from config.settings import settings
from core.memory.memory_types import MemoryType
from core.memory.postgres_memory_repository import (
    PostgresMemoryRepository,
)
from core.memory.user_scoped_memory import UserScopedMemory
from database.base import Base
from database.models import MemoryRecord, User


@pytest_asyncio.fixture
async def memory_environment():
    """
    Create an isolated schema in agentforge_test.

    This fixture deliberately overrides the database name so these
    tests cannot write to the development database.
    """
    test_url = make_url(settings.DATABASE_URL).set(
        database="agentforge_test"
    )

    engine = create_async_engine(
        test_url,
        poolclass=NullPool,
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
        autoflush=False,
    )

    user_a_id = uuid4()
    user_b_id = uuid4()

    async with session_factory() as session:
        session.add_all(
            [
                User(
                    id=user_a_id,
                    email=f"{user_a_id}@example.test",
                    username=f"user_{user_a_id.hex}",
                    password_hash="integration-test-hash",
                ),
                User(
                    id=user_b_id,
                    email=f"{user_b_id}@example.test",
                    username=f"user_{user_b_id.hex}",
                    password_hash="integration-test-hash",
                ),
            ]
        )
        await session.commit()

    repository = PostgresMemoryRepository(
        session_factory=session_factory
    )

    yield {
        "repository": repository,
        "session_factory": session_factory,
        "user_a_id": user_a_id,
        "user_b_id": user_b_id,
    }

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.mark.asyncio
async def test_users_cannot_read_each_others_memory(
    memory_environment,
):
    repository = memory_environment["repository"]
    user_a = memory_environment["user_a_id"]
    user_b = memory_environment["user_b_id"]

    memory_a = UserScopedMemory(user_a, repository)
    memory_b = UserScopedMemory(user_b, repository)

    await memory_a.store(
        MemoryType.SESSION,
        "last_execution",
        {"result": "User A private result"},
    )

    assert await memory_a.retrieve(
        MemoryType.SESSION,
        "last_execution",
    ) == {"result": "User A private result"}

    assert await memory_b.retrieve(
        MemoryType.SESSION,
        "last_execution",
    ) is None


@pytest.mark.asyncio
async def test_same_key_is_independent_for_each_user(
    memory_environment,
):
    repository = memory_environment["repository"]
    memory_a = UserScopedMemory(
        memory_environment["user_a_id"], repository
    )
    memory_b = UserScopedMemory(
        memory_environment["user_b_id"], repository
    )

    await memory_a.store(
        MemoryType.LONG_TERM,
        "preferred_language",
        "English",
    )

    await memory_b.store(
        MemoryType.LONG_TERM,
        "preferred_language",
        "Telugu",
    )

    assert await memory_a.retrieve(
        MemoryType.LONG_TERM,
        "preferred_language",
    ) == "English"

    assert await memory_b.retrieve(
        MemoryType.LONG_TERM,
        "preferred_language",
    ) == "Telugu"


@pytest.mark.asyncio
async def test_clear_only_affects_the_selected_user(
    memory_environment,
):
    repository = memory_environment["repository"]
    memory_a = UserScopedMemory(
        memory_environment["user_a_id"], repository
    )
    memory_b = UserScopedMemory(
        memory_environment["user_b_id"], repository
    )

    await memory_a.store(
        MemoryType.KNOWLEDGE,
        "fact",
        "A's fact",
    )
    await memory_b.store(
        MemoryType.KNOWLEDGE,
        "fact",
        "B's fact",
    )

    await memory_a.clear(MemoryType.KNOWLEDGE)

    assert await memory_a.retrieve(
        MemoryType.KNOWLEDGE,
        "fact",
    ) is None

    assert await memory_b.retrieve(
        MemoryType.KNOWLEDGE,
        "fact",
    ) == "B's fact"


@pytest.mark.asyncio
async def test_delete_only_affects_the_selected_user(
    memory_environment,
):
    repository = memory_environment["repository"]
    memory_a = UserScopedMemory(
        memory_environment["user_a_id"], repository
    )
    memory_b = UserScopedMemory(
        memory_environment["user_b_id"], repository
    )

    await memory_a.store(
        MemoryType.SESSION, "key", "A"
    )
    await memory_b.store(
        MemoryType.SESSION, "key", "B"
    )

    await memory_a.delete(MemoryType.SESSION, "key")

    assert await memory_a.retrieve(
        MemoryType.SESSION, "key"
    ) is None

    assert await memory_b.retrieve(
        MemoryType.SESSION, "key"
    ) == "B"


@pytest.mark.asyncio
async def test_working_memory_is_isolated_per_facade(
    memory_environment,
):
    repository = memory_environment["repository"]
    user_id = memory_environment["user_a_id"]

    execution_a = UserScopedMemory(user_id, repository)
    execution_b = UserScopedMemory(user_id, repository)

    await execution_a.store(
        MemoryType.WORKING,
        "temporary",
        "execution A",
    )

    assert await execution_a.retrieve(
        MemoryType.WORKING,
        "temporary",
    ) == "execution A"

    assert await execution_b.retrieve(
        MemoryType.WORKING,
        "temporary",
    ) is None


@pytest.mark.asyncio
async def test_concurrent_writes_do_not_create_duplicate_records(
    memory_environment,
):
    repository = memory_environment["repository"]
    user_id = memory_environment["user_a_id"]

    async def write_value(number: int):
        await repository.store(
            user_id=user_id,
            memory_type=MemoryType.LONG_TERM.value,
            key="concurrent_key",
            value={"writer": number},
            scope="user",
        )

    await asyncio.gather(
        *(write_value(number) for number in range(10))
    )

    value = await repository.retrieve(
        user_id=user_id,
        memory_type=MemoryType.LONG_TERM.value,
        key="concurrent_key",
        scope="user",
    )

    assert value in [
        {"writer": number}
        for number in range(10)
    ]

    async with memory_environment["session_factory"]() as session:
        result = await session.execute(
            select(func.count(MemoryRecord.id)).where(
                MemoryRecord.user_id == user_id,
                MemoryRecord.memory_type == "long_term",
                MemoryRecord.memory_key == "concurrent_key",
                MemoryRecord.scope == "user",
            )
        )

        assert result.scalar_one() == 1
