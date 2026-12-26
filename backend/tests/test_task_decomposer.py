from core.planner import TaskDecomposer


def test_task_decomposition():
    decomposer = TaskDecomposer()

    goal = "Research AI startups and create report"

    tasks = decomposer.decompose(
        goal,
        ["research", "generation"],
    )

    assert len(tasks) == 2

    research_task, generation_task = tasks

    assert research_task.metadata["capability"] == "research"
    assert goal in research_task.description

    assert generation_task.metadata["capability"] == "generation"
    assert goal in generation_task.description

    assert research_task.task_id in generation_task.dependencies
    assert research_task.task_id != generation_task.task_id
