
"""End-to-end RuntimeEngine recovery integration tests."""

import pytest

from types import SimpleNamespace
from types import MethodType

from core.planner.replanner import Replanner
from core.providers.provider_types import ProviderResponse
from core.runtime.runtime import RuntimeEngine
from core.runtime.runtime_types import AgentTask, ExecutionStatus


class RecoveryTestProvider:
    """Provider test double for final independent reflection."""

    name = "recovery-test-provider"

    def __init__(self):
        self.reflection_calls = 0

    async def generate(self, prompt, context):
        assert "independent result evaluator" in prompt.lower()

        self.reflection_calls += 1

        return ProviderResponse(
            content=(
                '{"success": true, '
                '"verified": true, '
                '"retry": false, '
                '"reason": "Recovered execution independently verified."}'
            ),
            provider="recovery-test-provider",
            model="test-model",
        )


class RecoveryTestPlanner:
    """Deterministic planner with one dependent task."""

    def __init__(self):
        self.replanner = Replanner()

    def create_plan(self, goal):
        criteria = {
            "description": "Task must complete successfully.",
            "checks": ["Execution returned a successful result."],
            "required_evidence": ["execution_result"],
            "metadata": {},
        }

        return SimpleNamespace(
            metadata={"plan_type": "recovery-integration-test"},
            tasks=[
                SimpleNamespace(
                    task_id="task-a",
                    description="Execute the initial task",
                    dependencies=[],
                    metadata={"success_criteria": criteria},
                ),
                SimpleNamespace(
                    task_id="task-b",
                    description="Execute the dependent task",
                    dependencies=["task-a"],
                    metadata={"success_criteria": criteria},
                ),
            ],
        )


@pytest.mark.asyncio
async def test_runtime_recovers_failed_task_and_resumes_downstream():
    provider = RecoveryTestProvider()

    runtime = RuntimeEngine(
        provider=provider,
        planner=RecoveryTestPlanner(),
    )

    execution_calls = []

    async def execute_task(self, task, context):
        execution_calls.append(task.task_id)

        if task.task_id == "task-a":
            raise RuntimeError("Simulated initial execution failure")

        if task.task_id == "retry_task-a_1":
            return {
                "evidence": "Recovery task completed successfully."
            }

        if task.task_id == "task-b":
            assert context.previous_results, (
                "Dependent task must receive recovered prerequisite output."
            )

            return {
                "evidence": "Downstream task completed successfully."
            }

        raise AssertionError(
            f"Unexpected task executed: {task.task_id}"
        )

    runtime.workflow_runner.execute_task = MethodType(
        execute_task,
        runtime.workflow_runner,
    )

    result = await runtime.execute(
        AgentTask(
            task_id="recovery-integration",
            goal="Complete a task and its dependent task",
        )
    )

    # Runtime must report success only after independent verification.
    assert result["status"] == "completed"
    assert result["retry_count"] == 1

    # Original task fails, recovery succeeds, downstream resumes.
    assert execution_calls == [
        "task-a",
        "retry_task-a_1",
        "task-b",
    ]

    # The actual final verifier must have evaluated the recovered workflow.
    assert result["reflection"]["success"] is True
    assert result["reflection"]["verified"] is True

    # Exactly one final AI evaluation is expected:
    # the initial deterministic checks fail before calling the provider.
    assert provider.reflection_calls == 1

    tasks = runtime.dispatcher.list_tasks()
    tasks_by_id = {task.task_id: task for task in tasks}

    assert tasks_by_id["task-a"].status == ExecutionStatus.ERROR
    assert tasks_by_id["retry_task-a_1"].status == ExecutionStatus.SUCCESS
    assert tasks_by_id["task-b"].status == ExecutionStatus.SUCCESS

    # Original failure remains auditable; successful retry supersedes it.
    assert tasks_by_id["task-a"].result is not None
    assert tasks_by_id["retry_task-a_1"].metadata["retries_task_id"] == "task-a"
