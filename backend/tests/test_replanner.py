from core.planner import (
    Replanner,
    ReplanRequest
)
import pytest


def test_replanning():


    replanner = Replanner()



    request = ReplanRequest(

        failed_task_id="task_001",

        reason=
        "Search tool unavailable"

    )


    result = replanner.replan(
        request
    )


    assert result.success is True


    assert len(result.new_tasks) == 1



def test_replanning_preserves_dependencies_and_success_criteria():
    replanner = Replanner()

    request = ReplanRequest(
        failed_task_id="analysis_001",
        reason="Analysis output was incomplete",
        metadata={
            "retry_number": 2,
            "dependencies": ["research_001"],
            "success_criteria": {
                "required_evidence": ["execution_result"],
            },
        },
    )

    result = replanner.replan(request)

    assert result.success is True
    retry = result.new_tasks[0]

    assert retry.task_id == "retry_analysis_001_2"
    assert retry.dependencies == ["research_001"]
    assert retry.metadata["retries_task_id"] == "analysis_001"
    assert retry.metadata["success_criteria"] == {
        "required_evidence": ["execution_result"],
    }


@pytest.mark.parametrize(
    "failed_task_id, reason",
    [
        ("", "Failure"),
        ("task_001", ""),
        (None, "Failure"),
        ("task_001", None),
    ],
)
def test_replanning_rejects_invalid_request(failed_task_id, reason):
    replanner = Replanner()

    result = replanner.replan(
        ReplanRequest(
            failed_task_id=failed_task_id,
            reason=reason,
        )
    )

    assert result.success is False
    assert result.new_tasks == []


def test_replanning_rejects_dependency_on_failed_task():
    replanner = Replanner()

    result = replanner.replan(
        ReplanRequest(
            failed_task_id="task_001",
            reason="Execution failed",
            metadata={
                "dependencies": ["task_001"],
            },
        )
    )

    assert result.success is False
    assert result.new_tasks == []
