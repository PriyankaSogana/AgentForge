
import pytest

from core.reflection.result_verifier import ResultVerifier
from core.runtime.runtime_types import RuntimeTask, ExecutionStatus


def make_task(task_id, status, result, evidence=None):
    return RuntimeTask(
        task_id=task_id,
        description=f"Task {task_id}",
        status=status,
        result=result,
        metadata={
            "success_criteria": {
                "required_evidence": (
                    evidence if evidence is not None else ["execution_result"]
                )
            }
        },
    )


def test_successful_execution_with_evidence():
    task = make_task(
        "A",
        ExecutionStatus.SUCCESS,
        {"findings": ["Finding one"]},
    )

    result = ResultVerifier().verify([task])

    assert result.success is True
    assert result.verified is True


def test_failed_execution_is_not_verified():
    task = make_task(
        "A",
        ExecutionStatus.ERROR,
        {"error": "Execution failed"},
    )

    result = ResultVerifier().verify([task])

    assert result.success is False
    assert result.verified is False


@pytest.mark.parametrize("output", [None, "", [], {}])
def test_empty_output_fails_evidence_check(output):
    task = make_task("A", ExecutionStatus.SUCCESS, output)

    result = ResultVerifier().verify([task])

    assert result.success is False
    assert result.verified is False


def test_unknown_evidence_type_fails_closed():
    task = make_task(
        "A",
        ExecutionStatus.SUCCESS,
        {"findings": ["Evidence"]},
        evidence=["external_document"],
    )

    result = ResultVerifier().verify([task])

    assert result.success is False
    assert result.verified is False


def test_empty_task_list_is_unverified():
    result = ResultVerifier().verify([])

    assert result.success is False
    assert result.verified is False


def test_multiple_tasks_require_all_to_pass():
    tasks = [
        make_task("A", ExecutionStatus.SUCCESS, {"output": "OK"}),
        make_task("B", ExecutionStatus.ERROR, {"error": "Failed"}),
    ]

    result = ResultVerifier().verify(tasks)

    assert result.success is False
    assert result.verified is False



def test_successful_retry_supersedes_only_its_original_failure():
    original = make_task(
        "A",
        ExecutionStatus.ERROR,
        {"error": "Initial execution failed"},
    )

    retry = RuntimeTask(
        task_id="retry_A_1",
        description="Retry task A",
        status=ExecutionStatus.SUCCESS,
        result={"output": "Recovered successfully"},
        metadata={
            "retries_task_id": "A",
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    result = ResultVerifier().verify([original, retry])

    assert result.success is True
    assert result.verified is True

    original_check = next(
        check
        for check in result.checks
        if check["task_id"] == "A"
        and check["check"] == "execution_status"
    )

    assert original_check["passed"] is True
    assert original_check["superseded_by_retry"] is True


def test_failed_retry_does_not_supersede_original_failure():
    original = make_task(
        "A",
        ExecutionStatus.ERROR,
        {"error": "Initial execution failed"},
    )

    retry = RuntimeTask(
        task_id="retry_A_1",
        description="Retry task A",
        status=ExecutionStatus.ERROR,
        result={"error": "Retry failed"},
        metadata={
            "retries_task_id": "A",
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    result = ResultVerifier().verify([original, retry])

    assert result.success is False
    assert result.verified is False


def test_successful_retry_does_not_hide_unrelated_failure():
    original = make_task(
        "A",
        ExecutionStatus.ERROR,
        {"error": "Initial execution failed"},
    )

    unrelated = make_task(
        "B",
        ExecutionStatus.ERROR,
        {"error": "Unrelated failure"},
    )

    retry = RuntimeTask(
        task_id="retry_A_1",
        description="Retry task A",
        status=ExecutionStatus.SUCCESS,
        result={"output": "Recovered"},
        metadata={
            "retries_task_id": "A",
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    result = ResultVerifier().verify([original, unrelated, retry])

    assert result.success is False
    assert result.verified is False


def test_retry_chain_can_recover_original_failure():
    original = make_task(
        "A",
        ExecutionStatus.ERROR,
        {"error": "Initial failure"},
    )

    first_retry = RuntimeTask(
        task_id="retry_A_1",
        description="First retry",
        status=ExecutionStatus.ERROR,
        result={"error": "First retry failed"},
        metadata={
            "retries_task_id": "A",
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    second_retry = RuntimeTask(
        task_id="retry_A_2",
        description="Second retry",
        status=ExecutionStatus.SUCCESS,
        result={"output": "Second retry recovered"},
        metadata={
            "retries_task_id": "A",
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    result = ResultVerifier().verify([
        original,
        first_retry,
        second_retry,
    ])

    assert result.success is True
    assert result.verified is True
