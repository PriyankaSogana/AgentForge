import pytest

from core.planner import Planner, PlannedTask, DependencyBuilder


def test_planner_generates_unique_plan_and_goal_ids():
    planner = Planner()

    first = planner.create_plan("Research AI startups and create report")
    second = planner.create_plan("Research AI startups and create report")

    assert first.plan_id != second.plan_id
    assert first.goal.goal_id != second.goal.goal_id


def test_planner_generates_unique_task_ids():
    plan = Planner().create_plan(
        "Research AI startups, analyze findings and create report"
    )

    task_ids = [task.task_id for task in plan.tasks]

    assert len(task_ids) == len(set(task_ids))


def test_analysis_depends_on_research():
    plan = Planner().create_plan(
        "Research AI startups, analyze findings and create report"
    )

    tasks = {task.metadata["capability"]: task for task in plan.tasks}

    assert tasks["research"].task_id in tasks["analysis"].dependencies
    assert tasks["analysis"].task_id in tasks["generation"].dependencies


def test_calculation_and_research_ids_are_distinct():
    plan = Planner().create_plan(
        "Research the market and calculate the percentage growth"
    )

    ids = [task.task_id for task in plan.tasks]

    assert len(ids) == len(set(ids))
    assert len(ids) == 2


def test_empty_goal_is_rejected():
    with pytest.raises(ValueError):
        Planner().create_plan("   ")


def test_missing_dependency_is_rejected():
    tasks = [
        PlannedTask(
            task_id="task_a",
            description="Analyze",
            dependencies=["missing"],
        )
    ]

    with pytest.raises(ValueError, match="missing dependency"):
        DependencyBuilder().build(tasks)


def test_dependency_cycle_is_rejected():
    tasks = [
        PlannedTask(
            task_id="task_a",
            description="Task A",
            dependencies=["task_b"],
        ),
        PlannedTask(
            task_id="task_b",
            description="Task B",
            dependencies=["task_a"],
        ),
    ]

    with pytest.raises(ValueError, match="cycle"):
        DependencyBuilder().build(tasks)


def test_success_criteria_are_attached_to_tasks():
    plan = Planner().create_plan("Create a report")

    assert plan.tasks
    assert "success_criteria" in plan.tasks[0].metadata
    assert plan.tasks[0].metadata["success_criteria"]["checks"]
