"""End-to-end specialist -> runtime -> permission -> container-tool tests.

The container boundary is replaced with a deterministic fake here. These
integration tests validate AgentForge orchestration and honest result handling;
they do not replace a separate smoke test against a real Docker daemon/image.
"""
import asyncio
import json
from types import SimpleNamespace

from core.agents.agent_manager import AgentManager
from core.registry.tool_registry import ToolRegistry
from core.runtime.runtime import RuntimeEngine
from core.security.permissions import Permissions
from tools.code_executor.tool import CodeExecutorTool


class FakeProvider:
    async def generate(self, prompt, context):
        return SimpleNamespace(content=json.dumps({
            "success": True,
            "verified": True,
            "retry": False,
            "reason": "The tool result contains the command execution evidence.",
        }))


class FakeToolProvider:
    def __init__(self, command):
        self.command = command
        self.prompts = []

    async def generate(self, prompt, context):
        self.prompts.append(prompt)
        return SimpleNamespace(content=json.dumps({
            "use_tool": True,
            "tool_name": "code_executor",
            "arguments": {"command": self.command},
            "reason": "Run the requested Python validation command.",
            "confidence": 1.0,
        }))


class FakePermissionService:
    def __init__(self, granted=True):
        self.granted = granted
        self.calls = []

    async def has_permission(self, user_id, permission):
        self.calls.append((user_id, permission))
        return self.granted


class FakeContainerExecutionService:
    def __init__(self, result):
        self.result = result
        self.calls = []

    async def execute(self, user_id, command):
        self.calls.append((user_id, command))
        return dict(self.result)


def build_agent_manager(command, container_result, permission_granted=True):
    user_id = "integration-user"
    registry = ToolRegistry()
    container_service = FakeContainerExecutionService(container_result)
    registry.register(CodeExecutorTool(execution_service=container_service))

    permissions = FakePermissionService(granted=permission_granted)
    tool_provider = FakeToolProvider(command)
    runtime = RuntimeEngine(
        provider=FakeProvider(),
        tool_provider=tool_provider,
        tools=registry,
        user_id=user_id,
        permission_service=permissions,
    )
    manager = AgentManager(runtime_engine=runtime)
    return manager, container_service, permissions, tool_provider, user_id


def test_developer_agent_runs_code_executor_through_runtime():
    manager, container, permissions, selector, user_id = build_agent_manager(
        ["python", "-m", "pytest", "-q", "tests"],
        {
            "exit_code": 0,
            "stdout": "12 passed in 0.42s",
            "stderr": "",
            "timed_out": False,
            "output_truncated": False,
        },
    )

    result = asyncio.run(manager.execute(
        "Run the unit tests and report the actual results."
    ))

    assert result["status"] == "completed"
    assert result["agent"] == "Developer Agent"
    assert len(selector.prompts) == 1
    assert "code_executor" in selector.prompts[0]
    assert container.calls == [(
        user_id,
        ["python", "-m", "pytest", "-q", "tests"],
    )]
    assert permissions.calls == [(user_id, Permissions.CODE_EXECUTION)]
    tool_result = result["result"][0][0]["result"]
    assert tool_result.success is True
    assert tool_result.output["exit_code"] == 0
    assert "12 passed" in tool_result.output["stdout"]
    assert tool_result.metadata["container_isolated"] is True


def test_developer_agent_does_not_execute_without_code_permission():
    manager, container, permissions, _, user_id = build_agent_manager(
        ["python", "-m", "pytest", "-q", "tests"],
        {
            "exit_code": 0,
            "stdout": "should not run",
            "stderr": "",
            "timed_out": False,
            "output_truncated": False,
        },
        permission_granted=False,
    )

    result = asyncio.run(manager.execute(
        "Run the unit tests and report the actual results."
    ))

    assert result["status"] == "failed"
    assert container.calls == []
    assert permissions.calls == [(user_id, Permissions.CODE_EXECUTION)]
    task_error = result["result"][0]["error"]
    assert "Required permission has not been granted" in task_error


def test_developer_agent_reports_nonzero_exit_and_captured_output():
    manager, container, permissions, _, user_id = build_agent_manager(
        ["python", "-m", "pytest", "-q", "tests"],
        {
            "exit_code": 1,
            "stdout": "1 failed, 4 passed",
            "stderr": "AssertionError: expected true",
            "timed_out": False,
            "output_truncated": False,
        },
    )

    result = asyncio.run(manager.execute(
        "Run the unit tests and report the actual results."
    ))

    assert result["status"] == "failed"
    assert container.calls
    assert permissions.calls == [(user_id, Permissions.CODE_EXECUTION)]
    task_error = result["result"][0]["error"]

    assert "exit_code=1" in task_error
    assert "1 failed, 4 passed" in task_error
    assert "AssertionError" in task_error
