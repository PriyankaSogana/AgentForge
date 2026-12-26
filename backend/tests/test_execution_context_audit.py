from core.runtime.execution_context import ExecutionContext
from core.tools.tool_result import ToolResult


def create_context():
    return ExecutionContext(
        task_id="task-123",
        goal="Analyze a dataset",
        user_id="user-123",
        execution_id="execution-123",
    )


def test_successful_tool_execution_is_recorded():
    context = create_context()

    result = ToolResult(
        success=True,
        tool_name="file_reader",
        output={"content": "sample"},
        execution_time=0.25,
        metadata={
            "invocation_id": "invocation-001",
            "execution_id": "execution-123",
            "policy_result": "allowed",
        },
    )

    context.store_tool_output("file_reader", result)

    assert context.tool_outputs["file_reader"] is result
    assert len(context.tool_execution_history) == 1

    record = context.tool_execution_history[0]

    assert record["invocation_id"] == "invocation-001"
    assert record["execution_id"] == "execution-123"
    assert record["tool_name"] == "file_reader"
    assert record["user_id"] == "user-123"
    assert record["task_id"] == "task-123"
    assert record["success"] is True
    assert record["execution_time"] == 0.25
    assert record["policy_result"] == "allowed"
    assert record["error_present"] is False
    assert record["timestamp"]


def test_denied_tool_execution_is_recorded():
    context = create_context()

    result = ToolResult(
        success=False,
        tool_name="file_writer",
        error="Required permission has not been granted",
        metadata={
            "invocation_id": "invocation-002",
            "execution_id": "execution-123",
            "policy_result": "denied",
        },
    )

    context.store_tool_output("file_writer", result)

    record = context.tool_execution_history[0]

    assert record["success"] is False
    assert record["policy_result"] == "denied"
    assert record["error_present"] is True


def test_multiple_invocations_are_recorded_individually():
    context = create_context()

    for index in range(3):
        result = ToolResult(
            success=True,
            tool_name="calculator",
            output=index,
            metadata={
                "invocation_id": f"invocation-{index}",
                "policy_result": "allowed",
            },
        )

        context.store_tool_output("calculator", result)

    assert len(context.tool_execution_history) == 3

    invocation_ids = [
        record["invocation_id"]
        for record in context.tool_execution_history
    ]

    assert invocation_ids == [
        "invocation-0",
        "invocation-1",
        "invocation-2",
    ]

    # tool_outputs intentionally retains only the latest result.
    assert context.tool_outputs["calculator"].output == 2


def test_audit_record_does_not_copy_sensitive_data():
    context = create_context()

    sensitive_content = "PRIVATE_CONTENT_DO_NOT_LOG"

    result = ToolResult(
        success=False,
        tool_name="file_reader",
        input={"path": sensitive_content},
        output={"content": sensitive_content},
        error=sensitive_content,
        metadata={
            "invocation_id": "invocation-004",
            "policy_result": "failed",
        },
    )

    context.store_tool_output("file_reader", result)

    record = context.tool_execution_history[0]

    assert sensitive_content not in str(record)
    assert record["error_present"] is True


def test_missing_metadata_is_handled_safely():
    context = create_context()

    result = ToolResult(
        success=False,
        tool_name="unknown",
        error="Execution failed",
    )

    context.store_tool_output("unknown", result)

    record = context.tool_execution_history[0]

    assert record["invocation_id"] is None
    assert record["execution_id"] == "execution-123"
    assert record["policy_result"] == "unknown"
    assert record["error_present"] is True
