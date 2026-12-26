import asyncio

import pytest

from core.runtime import (
    TaskDispatcher,
    RuntimeTask,
    WorkflowRunner,
)
from core.runtime.runtime_types import ExecutionStatus
from config.settings import settings


def add_task(dispatcher, task_id, dependencies=None):
    task = RuntimeTask(
        task_id=task_id,
        description=f"Task {task_id}",
        metadata={"dependencies": dependencies or []},
    )
    dispatcher.add_task(task)
    return task


def create_runner(dispatcher):
    return WorkflowRunner(dispatcher)


@pytest.mark.asyncio
async def test_workflow_runner():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "1")

    runner = create_runner(dispatcher)

    async def execute(task, context):
        return f"Completed {task.task_id}"

    runner.execute_task = execute

    result = await runner.run(None)

    assert result == ["Completed 1"]
    assert dispatcher.list_tasks()[0].status == ExecutionStatus.SUCCESS


@pytest.mark.asyncio
async def test_dependent_task_waits_for_dependency():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A")
    add_task(dispatcher, "B", ["A"])

    runner = create_runner(dispatcher)
    execution_order = []

    async def execute(task, context):
        execution_order.append(task.task_id)
        return f"Completed {task.task_id}"

    runner.execute_task = execute

    result = await runner.run(None)

    assert execution_order == ["A", "B"]
    assert result == ["Completed A", "Completed B"]


@pytest.mark.asyncio
async def test_independent_tasks_execute_concurrently(monkeypatch):
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A")
    add_task(dispatcher, "B")
    add_task(dispatcher, "C")

    runner = create_runner(dispatcher)
    monkeypatch.setattr(settings, "WORKFLOW_MAX_CONCURRENCY", 3)

    active = 0
    maximum_active = 0

    async def execute(task, context):
        nonlocal active, maximum_active

        active += 1
        maximum_active = max(maximum_active, active)

        await asyncio.sleep(0.05)

        active -= 1
        return f"Completed {task.task_id}"

    runner.execute_task = execute

    result = await runner.run(None)

    assert maximum_active == 3
    assert result == [
        "Completed A",
        "Completed B",
        "Completed C",
    ]


@pytest.mark.asyncio
async def test_concurrency_limit_is_respected(monkeypatch):
    dispatcher = TaskDispatcher()

    for task_id in ("A", "B", "C", "D"):
        add_task(dispatcher, task_id)

    runner = create_runner(dispatcher)
    monkeypatch.setattr(settings, "WORKFLOW_MAX_CONCURRENCY", 2)

    active = 0
    maximum_active = 0

    async def execute(task, context):
        nonlocal active, maximum_active

        active += 1
        maximum_active = max(maximum_active, active)

        await asyncio.sleep(0.05)

        active -= 1
        return task.task_id

    runner.execute_task = execute

    await runner.run(None)

    assert maximum_active == 2


@pytest.mark.asyncio
async def test_failed_dependency_blocks_downstream_tasks():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A")
    dependent = add_task(dispatcher, "B", ["A"])
    independent = add_task(dispatcher, "C")

    runner = create_runner(dispatcher)
    executed = []

    async def execute(task, context):
        executed.append(task.task_id)

        if task.task_id == "A":
            raise RuntimeError("Simulated failure")

        return f"Completed {task.task_id}"

    runner.execute_task = execute

    result = await runner.run(None)

    assert "A" in executed
    assert "C" in executed
    assert "B" not in executed

    assert dependent.status == ExecutionStatus.BLOCKED
    assert independent.status == ExecutionStatus.SUCCESS
    assert len(result) == 3


@pytest.mark.asyncio
async def test_missing_dependency_blocks_task():
    dispatcher = TaskDispatcher()
    task = add_task(dispatcher, "A", ["MISSING"])

    runner = create_runner(dispatcher)

    async def execute(task, context):
        pytest.fail("Task with missing dependency must not execute")

    runner.execute_task = execute

    result = await runner.run(None)

    assert task.status == ExecutionStatus.BLOCKED
    assert len(result) == 1


@pytest.mark.asyncio
async def test_dependency_cycle_blocks_remaining_tasks():
    dispatcher = TaskDispatcher()
    task_a = add_task(dispatcher, "A", ["B"])
    task_b = add_task(dispatcher, "B", ["A"])

    runner = create_runner(dispatcher)

    async def execute(task, context):
        pytest.fail("Cyclic tasks must not execute")

    runner.execute_task = execute

    result = await runner.run(None)

    assert task_a.status == ExecutionStatus.BLOCKED
    assert task_b.status == ExecutionStatus.BLOCKED
    assert len(result) == 2


@pytest.mark.asyncio
async def test_duplicate_runtime_task_ids_are_rejected():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A")
    add_task(dispatcher, "A")

    runner = create_runner(dispatcher)

    with pytest.raises(ValueError, match="Duplicate runtime task IDs"):
        await runner.run(None)


@pytest.mark.asyncio
async def test_self_dependency_is_rejected():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A", ["A"])

    runner = create_runner(dispatcher)

    with pytest.raises(ValueError, match="cannot depend on itself"):
        await runner.run(None)


@pytest.mark.asyncio
async def test_duplicate_dependencies_are_rejected():
    dispatcher = TaskDispatcher()
    add_task(dispatcher, "A", ["B", "B"])

    runner = create_runner(dispatcher)

    with pytest.raises(ValueError, match="Duplicate dependencies"):
        await runner.run(None)


@pytest.mark.asyncio
async def test_cancellation_propagates_and_cancels_task():
    dispatcher = TaskDispatcher()
    task = add_task(dispatcher, "A")

    runner = create_runner(dispatcher)
    started = asyncio.Event()

    async def execute(task, context):
        started.set()
        await asyncio.Event().wait()

    runner.execute_task = execute

    workflow = asyncio.create_task(runner.run(None))

    await asyncio.wait_for(started.wait(), timeout=2)

    workflow.cancel()

    with pytest.raises(asyncio.CancelledError):
        await workflow

    assert task.status == ExecutionStatus.ERROR
    assert task.result == "Execution cancelled"


@pytest.mark.asyncio
async def test_retry_task_can_depend_on_previously_completed_task():
    dispatcher = TaskDispatcher()

    original = add_task(dispatcher, "original")
    original.status = ExecutionStatus.SUCCESS
    original.result = {"output": "Original result"}

    retry = add_task(dispatcher, "retry", ["original"])

    runner = create_runner(dispatcher)
    received_contexts = []

    async def execute(task, context):
        received_contexts.append(context)
        return {"output": "Retry result"}

    runner.execute_task = execute

    result = await runner.run(None)

    assert retry.status == ExecutionStatus.SUCCESS
    assert len(result) == 1

    previous_results = received_contexts[0].previous_results
    assert {"output": "Original result"} in previous_results


@pytest.mark.asyncio
async def test_retry_task_is_blocked_by_previously_failed_dependency():
    dispatcher = TaskDispatcher()

    original = add_task(dispatcher, "original")
    original.status = ExecutionStatus.ERROR
    original.result = {"error": "Original task failed"}

    retry = add_task(dispatcher, "retry", ["original"])

    runner = create_runner(dispatcher)

    async def execute(task, context):
        pytest.fail("Retry must not execute after failed dependency")

    runner.execute_task = execute

    result = await runner.run(None)

    assert retry.status == ExecutionStatus.BLOCKED
    assert len(result) == 1


@pytest.mark.asyncio
async def test_successful_retry_reactivates_downstream_tasks():
    dispatcher = TaskDispatcher()

    original = add_task(dispatcher, "research")
    analysis = add_task(dispatcher, "analysis", ["research"])
    generation = add_task(dispatcher, "generation", ["analysis"])

    original.status = ExecutionStatus.ERROR
    original.result = {"error": "Initial research failure"}

    retry = add_task(
        dispatcher,
        "retry_research",
        [],
    )
    retry.metadata["retries_task_id"] = "research"

    runner = create_runner(dispatcher)
    executions = []

    async def execute(task, context):
        executions.append(task.task_id)

        return {
            "output": f"Completed {task.task_id}"
        }

    runner.execute_task = execute

    # The retry succeeds first.
    await runner.run(None)

    assert retry.status == ExecutionStatus.SUCCESS

    # Original failed record remains intact.
    assert original.status == ExecutionStatus.ERROR

    # Recovered original dependency allows downstream execution.
    resumed = await runner.run(None)

    assert analysis.status == ExecutionStatus.SUCCESS
    assert generation.status == ExecutionStatus.SUCCESS

    assert "analysis" in executions
    assert "generation" in executions

    assert len(resumed) == 2
