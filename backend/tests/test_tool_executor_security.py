
import asyncio

import pytest

from core.tools.tool_result import ToolResult
from executor.tool_executor import ToolExecutor


class FakeTool:
    input_schema = {
        "expression": "Mathematical expression"
    }

    async def execute(self, context, **kwargs):
        return ToolResult(
            success=True,
            tool_name="fake",
            output={"value": 42},
        )


class FakeRegistry:
    def __init__(self, tool=None):
        self.tool = tool or FakeTool()

    def get(self, name):
        if name == "fake":
            return self.tool
        return None


class FakeContext:
    user_id = "test-user"
    task_id = "test-task"
    execution_id = "test-execution"


class AuthorizationBypassToolExecutor(ToolExecutor):
    """
    Test-only executor for testing execution mechanics independently
    of the production authorization policy.

    Do not use this class in application code or security tests.
    """

    async def _authorize_tool(self, tool_name, user_id):
        return True, None


def test_executor_success_has_invocation_metadata():
    result = asyncio.run(
        AuthorizationBypassToolExecutor(FakeRegistry()).execute(
            "fake",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is True
    assert result.metadata["execution_id"]
    assert result.metadata["user_id"] == "test-user"
    assert result.metadata["policy_result"] == "allowed"


def test_executor_rejects_missing_arguments():
    result = asyncio.run(
        AuthorizationBypassToolExecutor(FakeRegistry()).execute(
            "fake",
            FakeContext(),
            {},
        )
    )

    assert result.success is False
    assert "expression" in result.error


def test_executor_rejects_unexpected_arguments():
    result = asyncio.run(
        AuthorizationBypassToolExecutor(FakeRegistry()).execute(
            "fake",
            FakeContext(),
            {
                "expression": "6*7",
                "unexpected": "value",
            },
        )
    )

    assert result.success is False
    assert "unexpected" in result.error


def test_executor_blocks_restricted_tool():
    class RestrictedRegistry:
        def get(self, name):
            return FakeTool()

    result = asyncio.run(
        ToolExecutor(RestrictedRegistry()).execute(
            "file_reader",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"


def test_executor_rejects_invalid_timeout():
    with pytest.raises(ValueError):
        ToolExecutor(FakeRegistry(), timeout_seconds=0)

    with pytest.raises(ValueError):
        ToolExecutor(FakeRegistry(), timeout_seconds=float("inf"))


def test_executor_handles_timeout():
    class SlowTool:
        input_schema = {}

        async def execute(self, context, **kwargs):
            await asyncio.sleep(1)

    class SlowRegistry:
        def get(self, name):
            return SlowTool()

    result = asyncio.run(
        AuthorizationBypassToolExecutor(
            SlowRegistry(),
            timeout_seconds=0.01,
        ).execute(
            "slow",
            FakeContext(),
            {},
        )
    )

    assert result.success is False
    assert "timed out" in result.error


def test_executor_handles_none_metadata_and_logs():
    class UnusualTool:
        input_schema = {}

        async def execute(self, context, **kwargs):
            return ToolResult(
                success=True,
                tool_name="unusual",
                metadata=None,
                logs=None,
            )

    class UnusualRegistry:
        def get(self, name):
            return UnusualTool()

    result = asyncio.run(
        AuthorizationBypassToolExecutor(UnusualRegistry()).execute(
            "unusual",
            FakeContext(),
            {},
        )
    )

    assert result.success is True
    assert isinstance(result.metadata, dict)
    assert isinstance(result.logs, list)


def test_formal_schema_validates_argument_types():
    class TypedTool:
        input_schema = {
            "type": "object",
            "properties": {
                "count": {"type": "integer"},
                "label": {"type": "string"},
            },
            "required": ["count"],
            "additionalProperties": False,
        }

    assert ToolExecutor.validate_input(
        TypedTool(),
        {"count": 10, "label": "test"},
    ) is None

    assert ToolExecutor.validate_input(
        TypedTool(),
        {"count": "10"},
    ) is not None

    assert ToolExecutor.validate_input(
        TypedTool(),
        {"count": 10, "extra": True},
    ) is not None


class PermissionAwareRegistry:
    def __init__(self, tool=None):
        self.tool = tool or FakeTool()

    def get(self, name):
        if name in {
            "file_reader",
            "file_writer",
            "http_client",
            "web_search",
            "fake",
        }:
            return self.tool
        return None


class FakePermissionService:
    def __init__(self, granted=True, should_raise=False):
        self.granted = granted
        self.should_raise = should_raise
        self.calls = []

    async def has_permission(self, user_id, permission):
        self.calls.append((user_id, permission))

        if self.should_raise:
            raise RuntimeError("Simulated permission database failure")

        return self.granted


class ExecutionTrackingTool(FakeTool):
    def __init__(self):
        self.execution_count = 0

    async def execute(self, context, **kwargs):
        self.execution_count += 1
        return await super().execute(context, **kwargs)


def test_executor_denies_tool_without_required_permission():
    permission_service = FakePermissionService(granted=False)

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(),
            permission_service=permission_service,
        ).execute(
            "file_reader",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert len(permission_service.calls) == 1
    assert permission_service.calls[0][1] == "filesystem_access"


def test_executor_denies_tool_when_permission_service_missing():
    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(),
            permission_service=None,
        ).execute(
            "file_reader",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"


def test_executor_denies_tool_when_permission_service_raises():
    permission_service = FakePermissionService(should_raise=True)

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(),
            permission_service=permission_service,
        ).execute(
            "file_reader",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"


def test_granted_permission_does_not_bypass_network_tool_policy():
    permission_service = FakePermissionService(granted=True)
    tool = ExecutionTrackingTool()

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(tool),
            permission_service=permission_service,
        ).execute(
            "http_client",
            FakeContext(),
            {"expression": "6*7"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert "disabled pending" in result.error
    assert tool.execution_count == 0
    assert permission_service.calls[0][1] == "internet_access"


def test_unmapped_tool_is_denied_by_default():
    executor = ToolExecutor(
        tool_registry=PermissionAwareRegistry(),
        permission_service=None,
    )

    result = asyncio.run(
        executor.execute(
            "unmapped_tool",
            FakeContext(),
            {},
        )
    )

    assert result.success is False
    assert "not registered" in result.error.lower() or (
        "not authorized" in result.error.lower()
    )


def test_web_search_denied_without_internet_permission():
    permission_service = FakePermissionService(granted=False)
    tool = ExecutionTrackingTool()

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(tool),
            permission_service=permission_service,
        ).execute(
            "web_search",
            FakeContext(),
            {"expression": "test"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert "permission" in result.error.lower()
    assert permission_service.calls == [
        ("test-user", "internet_access")
    ]
    assert tool.execution_count == 0


def test_web_search_executes_with_internet_permission():
    permission_service = FakePermissionService(granted=True)
    tool = ExecutionTrackingTool()

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(tool),
            permission_service=permission_service,
        ).execute(
            "web_search",
            FakeContext(),
            {"expression": "test"},
        )
    )

    assert result.success is True
    assert result.metadata["policy_result"] == "allowed"
    assert tool.execution_count == 1
    assert permission_service.calls == [
        ("test-user", "internet_access")
    ]


def test_specialist_allowlist_denies_unlisted_tool():
    permission_service = FakePermissionService(granted=True)
    tool = ExecutionTrackingTool()
    context = FakeContext()
    context.metadata = {
        "agent_allowed_tools": ["document_reader"]
    }

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(tool),
            permission_service=permission_service,
        ).execute(
            "web_search",
            context,
            {"expression": "test"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert "not allowed for the active specialist" in result.error

    # Allowlist rejection happens before permission lookup.
    assert permission_service.calls == []
    assert tool.execution_count == 0

def test_web_search_denied_when_permission_service_missing():
    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(),
            permission_service=None,
        ).execute(
            "web_search",
            FakeContext(),
            {"expression": "test"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert result.error == "Permission service is unavailable"


def test_web_search_denied_when_permission_check_fails():
    permission_service = FakePermissionService(
        granted=True,
        should_raise=True,
    )

    result = asyncio.run(
        ToolExecutor(
            PermissionAwareRegistry(),
            permission_service=permission_service,
        ).execute(
            "web_search",
            FakeContext(),
            {"expression": "test"},
        )
    )

    assert result.success is False
    assert result.metadata["policy_result"] == "denied"
    assert result.error == "Permission verification failed"
