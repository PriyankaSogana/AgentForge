from types import SimpleNamespace
from uuid import uuid4

import pytest

from core.security.workspace import WorkspaceService
from tools.file_reader.tool import FileReaderTool
from tools.file_writer.tool import FileWriterTool


@pytest.fixture
def workspace(tmp_path):
    return WorkspaceService(root=tmp_path / "workspaces")


@pytest.fixture
def user_id():
    return str(uuid4())


@pytest.fixture
def context(user_id):
    return SimpleNamespace(user_id=user_id)


@pytest.mark.asyncio
async def test_writer_creates_file_in_authenticated_workspace(
    workspace, context
):
    tool = FileWriterTool(workspace)

    result = await tool.execute(
        context,
        path="outputs/report.txt",
        content="AgentForge secure output",
    )

    assert result.success is True
    assert workspace.read_text(
        context.user_id, "outputs/report.txt"
    ) == "AgentForge secure output"


@pytest.mark.asyncio
async def test_reader_reads_authenticated_users_file(
    workspace, context
):
    workspace.write_text(
        context.user_id,
        "uploads/input.txt",
        "Private input",
    )

    tool = FileReaderTool(workspace)

    result = await tool.execute(
        context,
        path="uploads/input.txt",
    )

    assert result.success is True
    assert result.output["content"] == "Private input"


@pytest.mark.asyncio
async def test_reader_rejects_missing_identity(workspace):
    tool = FileReaderTool(workspace)

    result = await tool.execute(
        SimpleNamespace(user_id=None),
        path="uploads/input.txt",
    )

    assert result.success is False
    assert "identity" in result.error.lower()


@pytest.mark.asyncio
async def test_writer_rejects_missing_identity(workspace):
    tool = FileWriterTool(workspace)

    result = await tool.execute(
        SimpleNamespace(user_id=None),
        path="outputs/report.txt",
        content="Private",
    )

    assert result.success is False
    assert "identity" in result.error.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    [
        "../outside.txt",
        "../../etc/passwd",
        "/etc/passwd",
        "outputs/../../outside.txt",
    ],
)
async def test_reader_rejects_unsafe_paths(workspace, context, path):
    tool = FileReaderTool(workspace)

    result = await tool.execute(context, path=path)

    assert result.success is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    [
        "../outside.txt",
        "../../etc/passwd",
        "/tmp/agentforge-attack.txt",
    ],
)
async def test_writer_rejects_unsafe_paths(workspace, context, path):
    tool = FileWriterTool(workspace)

    result = await tool.execute(
        context,
        path=path,
        content="Should never escape workspace",
    )

    assert result.success is False


@pytest.mark.asyncio
async def test_reader_cannot_read_another_users_file(workspace):
    user_a = str(uuid4())
    user_b = str(uuid4())

    workspace.write_text(
        user_a,
        "outputs/private.txt",
        "User A secret",
    )

    tool = FileReaderTool(workspace)

    result = await tool.execute(
        SimpleNamespace(user_id=user_b),
        path=f"../{user_a}/outputs/private.txt",
    )

    assert result.success is False


@pytest.mark.asyncio
async def test_writer_cannot_write_another_users_file(workspace):
    user_a = str(uuid4())
    user_b = str(uuid4())

    workspace.initialize_user_workspace(user_a)

    tool = FileWriterTool(workspace)

    result = await tool.execute(
        SimpleNamespace(user_id=user_b),
        path=f"../{user_a}/outputs/attack.txt",
        content="Unauthorized",
    )

    assert result.success is False
    assert not (
        workspace.get_user_root(user_a) / "outputs" / "attack.txt"
    ).exists()


@pytest.mark.asyncio
async def test_writer_rejects_non_text_content(workspace, context):
    tool = FileWriterTool(workspace)

    result = await tool.execute(
        context,
        path="outputs/report.txt",
        content={"unexpected": "object"},
    )

    assert result.success is False


@pytest.mark.asyncio
async def test_writer_rejects_missing_content(workspace, context):
    tool = FileWriterTool(workspace)

    result = await tool.execute(
        context,
        path="outputs/report.txt",
    )

    assert result.success is False


@pytest.mark.asyncio
async def test_reader_rejects_missing_file(workspace, context):
    tool = FileReaderTool(workspace)

    result = await tool.execute(
        context,
        path="uploads/missing.txt",
    )

    assert result.success is False



from core.runtime.execution_context import ExecutionContext
from core.security.permissions import Permissions
from executor.tool_executor import ToolExecutor


class FileToolRegistry:
    def __init__(self, *tools):
        self.tools = {tool.name: tool for tool in tools}

    def get(self, name):
        if name not in self.tools:
            raise KeyError(name)
        return self.tools[name]


class FilePermissionService:
    def __init__(self, granted=True):
        self.granted = granted
        self.calls = []

    async def has_permission(self, user_id, permission):
        self.calls.append((user_id, permission))
        return self.granted


@pytest.mark.asyncio
async def test_executor_writes_file_with_permission(workspace, user_id):
    writer = FileWriterTool(workspace)
    registry = FileToolRegistry(writer)
    permissions = FilePermissionService(granted=True)

    executor = ToolExecutor(
        registry,
        permission_service=permissions,
    )

    context = ExecutionContext(
        task_id="task-write",
        goal="Save a report",
        user_id=user_id,
    )

    result = await executor.execute(
        "file_writer",
        context,
        {
            "path": "outputs/report.txt",
            "content": "Created through ToolExecutor",
        },
    )

    assert result.success is True
    assert workspace.read_text(
        user_id, "outputs/report.txt"
    ) == "Created through ToolExecutor"

    assert permissions.calls == [
        (user_id, Permissions.FILESYSTEM_ACCESS)
    ]


@pytest.mark.asyncio
async def test_executor_reads_file_with_permission(workspace, user_id):
    workspace.write_text(
        user_id,
        "uploads/input.txt",
        "Private uploaded content",
    )

    reader = FileReaderTool(workspace)
    registry = FileToolRegistry(reader)
    permissions = FilePermissionService(granted=True)

    executor = ToolExecutor(
        registry,
        permission_service=permissions,
    )

    context = ExecutionContext(
        task_id="task-read",
        goal="Read an uploaded document",
        user_id=user_id,
    )

    result = await executor.execute(
        "file_reader",
        context,
        {"path": "uploads/input.txt"},
    )

    assert result.success is True
    assert result.output["content"] == "Private uploaded content"
    assert result.metadata["policy_result"] == "allowed"


@pytest.mark.asyncio
async def test_executor_denies_file_write_without_permission(
    workspace, user_id
):
    writer = FileWriterTool(workspace)
    registry = FileToolRegistry(writer)
    permissions = FilePermissionService(granted=False)

    executor = ToolExecutor(
        registry,
        permission_service=permissions,
    )

    context = ExecutionContext(
        task_id="task-denied",
        goal="Attempt unauthorized file write",
        user_id=user_id,
    )

    result = await executor.execute(
        "file_writer",
        context,
        {
            "path": "outputs/blocked.txt",
            "content": "Must not be written",
        },
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert not (
        workspace.get_user_root(user_id)
        / "outputs"
        / "blocked.txt"
    ).exists()


@pytest.mark.asyncio
async def test_executor_denies_file_tool_without_user_identity(workspace):
    writer = FileWriterTool(workspace)
    registry = FileToolRegistry(writer)
    permissions = FilePermissionService(granted=True)

    executor = ToolExecutor(
        registry,
        permission_service=permissions,
    )

    context = ExecutionContext(
        task_id="task-no-user",
        goal="Attempt write without identity",
        user_id=None,
    )

    result = await executor.execute(
        "file_writer",
        context,
        {
            "path": "outputs/blocked.txt",
            "content": "Must not be written",
        },
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert permissions.calls == []


@pytest.mark.asyncio
async def test_executor_returns_clean_error_for_missing_tool():
    executor = ToolExecutor(
        FileToolRegistry(),
        permission_service=FilePermissionService(),
    )

    context = ExecutionContext(
        task_id="task-missing",
        goal="Use an unavailable tool",
        user_id=str(uuid4()),
    )

    result = await executor.execute(
        "missing_tool",
        context,
        {},
    )

    assert result.success is False
    assert result.error == "Tool is not registered"
    assert result.metadata["policy_result"] == "denied"
