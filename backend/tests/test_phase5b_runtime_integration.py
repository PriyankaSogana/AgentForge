
import asyncio
import json
import uuid
from types import SimpleNamespace

import pytest

from config.settings import settings
from core.registry.tool_registry import ToolRegistry
from core.runtime.execution_context import ExecutionContext
from core.runtime.task_dispatcher import TaskDispatcher
from core.runtime.workflow_runner import WorkflowRunner
from core.security.workspace import WorkspaceService
from core.runtime.runtime_types import ExecutionStatus


class FakeToolProvider:
    """Returns a controlled tool-selection decision."""

    def __init__(self, decision):
        self.decision = decision
        self.prompts = []

    async def generate(self, prompt, context):
        self.prompts.append(prompt)
        return SimpleNamespace(
            content=json.dumps(self.decision)
        )


class FakePermissionService:
    """Controllable permission service for integration tests."""

    def __init__(self, granted=True):
        self.granted = granted
        self.calls = []

    async def has_permission(self, user_id, permission):
        self.calls.append((user_id, permission))
        return self.granted


def create_runtime_components(monkeypatch, tmp_path, decision,
                               permission_granted=True):
    """Build the real tool execution path with an isolated workspace."""

    workspace_root = tmp_path / "workspaces"

    monkeypatch.setattr(
        settings,
        "WORKSPACE_ROOT",
        str(workspace_root),
    )

    workspace = WorkspaceService(root=str(workspace_root))

    registry = ToolRegistry()
    registry.discover_tools()

    assert registry.get("document_reader") is not None
    assert registry.get("data_analyzer") is not None

    permission_service = FakePermissionService(
        granted=permission_granted
    )

    provider = FakeToolProvider(decision)

    dispatcher = TaskDispatcher()

    runner = WorkflowRunner(
        dispatcher=dispatcher,
        tool_provider=provider,
        tools=registry,
        permission_service=permission_service,
    )

    return (
        workspace,
        registry,
        permission_service,
        provider,
        dispatcher,
        runner,
    )


def execute_workflow(runner, dispatcher, user_id, description):
    task = dispatcher.create_task(
        task_id=str(uuid.uuid4()),
        description=description,
    )

    context = ExecutionContext(
        task_id=task.task_id,
        goal=description,
        user_id=str(user_id),
    )

    results = asyncio.run(runner.run(context))

    return task, context, results


def test_document_reader_executes_through_runtime(
    monkeypatch,
    tmp_path,
):
    user_id = str(uuid.uuid4())

    decision = {
        "tool_name": "document_reader",
        "arguments": {
            "path": "uploads/brief.md",
            "max_chars": 10000,
        },
        "reason": "Read the uploaded document",
        "confidence": 0.99,
    }

    (
        workspace,
        registry,
        permissions,
        provider,
        dispatcher,
        runner,
    ) = create_runtime_components(
        monkeypatch,
        tmp_path,
        decision,
    )

    workspace.initialize_user_workspace(user_id)

    workspace.write_text(
        user_id,
        "uploads/brief.md",
        "# AgentForge\n\nRuntime integration test document.",
    )

    task, context, results = execute_workflow(
        runner,
        dispatcher,
        user_id,
        "Read the uploaded Markdown document",
    )

    assert task.status == ExecutionStatus.SUCCESS
    assert len(results) == 1

    tool_execution = results[0][0]

    assert tool_execution["tool"] == "document_reader"

    tool_result = tool_execution["result"]

    assert tool_result.success is True
    assert "AgentForge" in str(tool_result.output)

    assert len(provider.prompts) == 1
    assert permissions.calls

    assert len(context.tool_execution_history) == 1

    audit = context.tool_execution_history[0]

    assert audit["tool_name"] == "document_reader"
    assert audit["user_id"] == user_id
    assert audit["success"] is True
    assert audit["policy_result"] == "allowed"


def test_data_analyzer_executes_through_runtime(
    monkeypatch,
    tmp_path,
):
    user_id = str(uuid.uuid4())

    decision = {
        "tool_name": "data_analyzer",
        "arguments": {
            "path": "uploads/sales.csv",
        },
        "reason": "Analyze the uploaded CSV dataset",
        "confidence": 0.99,
    }

    (
        workspace,
        registry,
        permissions,
        provider,
        dispatcher,
        runner,
    ) = create_runtime_components(
        monkeypatch,
        tmp_path,
        decision,
    )

    workspace.initialize_user_workspace(user_id)

    workspace.write_text(
        user_id,
        "uploads/sales.csv",
        "region,revenue\nNorth,100\nSouth,200\nEast,300\n",
    )

    task, context, results = execute_workflow(
        runner,
        dispatcher,
        user_id,
        "Analyze the sales CSV dataset",
    )

    assert task.status == ExecutionStatus.SUCCESS
    assert len(results) == 1

    tool_execution = results[0][0]

    assert tool_execution["tool"] == "data_analyzer"

    tool_result = tool_execution["result"]

    assert tool_result.success is True

    output = tool_result.output

    assert output["row_count"] == 3
    assert output["column_count"] == 2

    assert len(context.tool_execution_history) == 1
    assert context.tool_execution_history[0]["success"] is True


def test_runtime_denies_document_access_without_permission(
    monkeypatch,
    tmp_path,
):
    user_id = str(uuid.uuid4())

    decision = {
        "tool_name": "document_reader",
        "arguments": {
            "path": "uploads/private.md",
        },
        "reason": "Read the private document",
        "confidence": 0.99,
    }

    (
        workspace,
        registry,
        permissions,
        provider,
        dispatcher,
        runner,
    ) = create_runtime_components(
        monkeypatch,
        tmp_path,
        decision,
        permission_granted=False,
    )

    workspace.initialize_user_workspace(user_id)

    workspace.write_text(
        user_id,
        "uploads/private.md",
        "Private document content",
    )

    task, context, results = execute_workflow(
        runner,
        dispatcher,
        user_id,
        "Read the private document",
    )

    assert task.status == ExecutionStatus.ERROR

    assert permissions.calls

    assert len(context.tool_execution_history) == 1

    audit = context.tool_execution_history[0]

    assert audit["tool_name"] == "document_reader"
    assert audit["success"] is False
    assert audit["policy_result"] == "denied"


def test_runtime_cannot_read_another_users_workspace(
    monkeypatch,
    tmp_path,
):
    user_a = str(uuid.uuid4())
    user_b = str(uuid.uuid4())

    decision = {
        "tool_name": "document_reader",
        "arguments": {
            "path": "uploads/private.md",
        },
        "reason": "Read the document",
        "confidence": 0.99,
    }

    (
        workspace,
        registry,
        permissions,
        provider,
        dispatcher,
        runner,
    ) = create_runtime_components(
        monkeypatch,
        tmp_path,
        decision,
        permission_granted=True,
    )

    workspace.initialize_user_workspace(user_a)
    workspace.initialize_user_workspace(user_b)

    workspace.write_text(
        user_a,
        "uploads/private.md",
        "This belongs to User A.",
    )

    task, context, results = execute_workflow(
        runner,
        dispatcher,
        user_b,
        "Read the document",
    )

    assert task.status == ExecutionStatus.ERROR

    assert len(context.tool_execution_history) == 1

    audit = context.tool_execution_history[0]

    assert audit["user_id"] == user_b
    assert audit["success"] is False
    assert audit["policy_result"] == "allowed"

    assert "User A" not in str(results)


def test_runtime_rejects_unregistered_tool_selection(
    monkeypatch,
    tmp_path,
):
    user_id = str(uuid.uuid4())

    decision = {
        "tool_name": "nonexistent_tool",
        "arguments": {},
        "reason": "Attempt an unavailable tool",
        "confidence": 0.99,
    }

    (
        workspace,
        registry,
        permissions,
        provider,
        dispatcher,
        runner,
    ) = create_runtime_components(
        monkeypatch,
        tmp_path,
        decision,
    )

    task, context, results = execute_workflow(
        runner,
        dispatcher,
        user_id,
        "Execute an unavailable tool",
    )

    assert task.status == ExecutionStatus.ERROR
    assert results
    assert not context.tool_execution_history
