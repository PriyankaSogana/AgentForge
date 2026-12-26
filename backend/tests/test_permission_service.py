"""PostgreSQL integration tests for user-scoped permissions."""

import os
from uuid import uuid4

import pytest
import pytest_asyncio

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from config.settings import settings
from core.security.permission_service import PermissionService
from database.base import Base
from database.models import User
from types import SimpleNamespace

from core.runtime.execution_context import ExecutionContext
from core.security.permissions import Permissions
from core.security.workspace import WorkspaceService
from executor.tool_executor import ToolExecutor
from tools.file_reader.tool import FileReaderTool
from tools.file_writer.tool import FileWriterTool


def get_test_database_url():
    """Allow integration tests to connect only to agentforge_test."""

    configured_url = os.getenv("AGENTFORGE_TEST_DATABASE_URL")

    if configured_url:
        url = make_url(configured_url)
    else:
        url = make_url(settings.DATABASE_URL).set(
            database="agentforge_test"
        )

    if url.database != "agentforge_test":
        raise RuntimeError(
            "Permission integration tests refused to run against "
            f"database '{url.database}'."
        )

    if url.get_backend_name() != "postgresql":
        raise RuntimeError(
            "Permission integration tests require PostgreSQL."
        )

    return url


@pytest_asyncio.fixture
async def permission_environment():
    """Create an isolated permission-test database environment."""

    engine = create_async_engine(
        get_test_database_url(),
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
                    email=f"{user_a_id}@permission.test",
                    username=f"user_{user_a_id.hex}",
                    password_hash="integration-test-hash",
                ),
                User(
                    id=user_b_id,
                    email=f"{user_b_id}@permission.test",
                    username=f"user_{user_b_id.hex}",
                    password_hash="integration-test-hash",
                ),
            ]
        )
        await session.commit()

    service = PermissionService(session_factory)

    yield {
        "service": service,
        "user_a_id": user_a_id,
        "user_b_id": user_b_id,
    }

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.mark.asyncio
async def test_grant_permission_allows_access(permission_environment):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    await service.grant_permission(user_id, "filesystem_access")

    assert await service.has_permission(
        user_id, "filesystem_access"
    ) is True


@pytest.mark.asyncio
async def test_missing_permission_is_denied(permission_environment):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    assert await service.has_permission(
        user_id, "internet_access"
    ) is False


@pytest.mark.asyncio
async def test_revoke_permission_denies_access(permission_environment):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    await service.grant_permission(user_id, "filesystem_access")

    assert await service.has_permission(
        user_id, "filesystem_access"
    ) is True

    revoked = await service.revoke_permission(
        user_id, "filesystem_access"
    )

    assert revoked is True
    assert await service.has_permission(
        user_id, "filesystem_access"
    ) is False


@pytest.mark.asyncio
async def test_revoke_missing_permission_returns_false(
    permission_environment,
):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    assert await service.revoke_permission(
        user_id, "filesystem_access"
    ) is False


@pytest.mark.asyncio
async def test_permissions_are_isolated_between_users(
    permission_environment,
):
    service = permission_environment["service"]
    user_a = permission_environment["user_a_id"]
    user_b = permission_environment["user_b_id"]

    await service.grant_permission(user_a, "filesystem_access")

    assert await service.has_permission(
        user_a, "filesystem_access"
    ) is True

    assert await service.has_permission(
        user_b, "filesystem_access"
    ) is False


@pytest.mark.asyncio
async def test_grant_reactivates_revoked_permission(
    permission_environment,
):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    await service.grant_permission(user_id, "internet_access")
    await service.revoke_permission(user_id, "internet_access")

    await service.grant_permission(user_id, "internet_access")

    assert await service.has_permission(
        user_id, "internet_access"
    ) is True


@pytest.mark.asyncio
async def test_get_user_permissions_returns_only_active_grants(
    permission_environment,
):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    await service.grant_permission(user_id, "filesystem_access")
    await service.grant_permission(user_id, "internet_access")
    await service.grant_permission(user_id, "email_access")

    await service.revoke_permission(user_id, "email_access")

    permissions = await service.get_user_permissions(user_id)

    assert set(permissions) == {
        "filesystem_access",
        "internet_access",
    }


@pytest.mark.asyncio
async def test_has_permission_fails_closed_on_database_failure():
    class BrokenSessionFactory:
        def __call__(self):
            raise RuntimeError("Simulated database failure")

    service = PermissionService(BrokenSessionFactory())

    assert await service.has_permission(
        str(uuid4()), "filesystem_access"
    ) is False


@pytest.mark.asyncio
async def test_invalid_user_id_fails_closed():
    class UnusedSessionFactory:
        def __call__(self):
            raise AssertionError("Database must not be accessed")

    service = PermissionService(UnusedSessionFactory())

    assert await service.has_permission(
        "not-a-valid-uuid", "filesystem_access"
    ) is False


@pytest.mark.asyncio
async def test_grant_rejects_invalid_user_id(permission_environment):
    service = permission_environment["service"]

    with pytest.raises(ValueError):
        await service.grant_permission(
            "not-a-valid-uuid", "filesystem_access"
        )


@pytest.mark.asyncio
async def test_grant_rejects_invalid_permission(permission_environment):
    service = permission_environment["service"]
    user_id = permission_environment["user_a_id"]

    with pytest.raises(ValueError):
        await service.grant_permission(user_id, "")


class IntegrationFileToolRegistry:
    def __init__(self, *tools):
        self.tools = {tool.name: tool for tool in tools}

    def get(self, name):
        if name not in self.tools:
            raise KeyError(name)
        return self.tools[name]


@pytest.mark.asyncio
async def test_postgres_permissions_control_user_scoped_file_access(
    permission_environment,
    tmp_path,
):
    service = permission_environment["service"]
    user_a_id = str(permission_environment["user_a_id"])
    user_b_id = str(permission_environment["user_b_id"])

    workspace = WorkspaceService(root=tmp_path / "workspaces")

    writer = FileWriterTool(workspace)
    reader = FileReaderTool(workspace)

    registry = IntegrationFileToolRegistry(writer, reader)

    executor = ToolExecutor(
        registry,
        permission_service=service,
    )

    user_a_context = ExecutionContext(
        task_id="postgres-file-write",
        goal="Create a private report",
        user_id=user_a_id,
    )

    user_b_context = ExecutionContext(
        task_id="postgres-file-read",
        goal="Read another user's report",
        user_id=user_b_id,
    )

    # 1. User A initially has no filesystem permission.
    denied_result = await executor.execute(
        "file_writer",
        user_a_context,
        {
            "path": "outputs/private-report.txt",
            "content": "User A private report",
        },
    )

    assert denied_result.success is False
    assert denied_result.metadata["policy_result"] == "denied"

    # 2. Grant User A permission in PostgreSQL.
    await service.grant_permission(
        user_a_id,
        Permissions.FILESYSTEM_ACCESS,
    )

    assert await service.has_permission(
        user_a_id,
        Permissions.FILESYSTEM_ACCESS,
    ) is True

    # 3. User A writes through the real ToolExecutor.
    write_result = await executor.execute(
        "file_writer",
        user_a_context,
        {
            "path": "outputs/private-report.txt",
            "content": "User A private report",
        },
    )

    assert write_result.success is True
    assert write_result.metadata["policy_result"] == "allowed"

    # 4. User A reads the file through the real ToolExecutor.
    read_result = await executor.execute(
        "file_reader",
        user_a_context,
        {"path": "outputs/private-report.txt"},
    )

    assert read_result.success is True
    assert read_result.output["content"] == "User A private report"

    # 5. Revoke User A's permission in PostgreSQL.
    revoked = await service.revoke_permission(
        user_a_id,
        Permissions.FILESYSTEM_ACCESS,
    )

    assert revoked is True

    assert await service.has_permission(
        user_a_id,
        Permissions.FILESYSTEM_ACCESS,
    ) is False

    # User A must now be denied, even though the file exists.
    revoked_read_result = await executor.execute(
        "file_reader",
        user_a_context,
        {"path": "outputs/private-report.txt"},
    )

    assert revoked_read_result.success is False
    assert revoked_read_result.metadata["policy_result"] == "denied"

    # 6. Grant User B the same permission.
    await service.grant_permission(
        user_b_id,
        Permissions.FILESYSTEM_ACCESS,
    )

    assert await service.has_permission(
        user_b_id,
        Permissions.FILESYSTEM_ACCESS,
    ) is True

    # User B still cannot read User A's workspace.
    cross_user_result = await executor.execute(
        "file_reader",
        user_b_context,
        {"path": "outputs/private-report.txt"},
    )

    assert cross_user_result.success is False
    assert cross_user_result.metadata["policy_result"] == "allowed"

    # Permission was allowed, but User B's isolated workspace
    # does not contain User A's file.
    assert cross_user_result.error is not None

    # Verify User A's original file remains intact.
    assert workspace.read_text(
        user_a_id,
        "outputs/private-report.txt",
    ) == "User A private report"