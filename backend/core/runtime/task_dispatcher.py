
"""
AgentForge Task Dispatcher.

Responsible for task scheduling and execution flow.
"""

from typing import List

from core.runtime.runtime_types import (
    RuntimeTask,
    ExecutionStatus,
)


class TaskDispatcher:
    """Manages agent tasks."""

    def __init__(self):
        self.tasks: List[RuntimeTask] = []

    def add_task(self, task: RuntimeTask):
        """Add task to queue."""
        self.tasks.append(task)

    def create_task(
        self,
        task_id: str,
        description: str,
        dependencies=None,
        metadata=None,
    ):
        """Create and register a RuntimeTask."""

        task_metadata = dict(metadata or {})
        task_metadata["dependencies"] = list(dependencies or [])

        task = RuntimeTask(
            task_id=task_id,
            description=description,
            metadata=task_metadata,
        )

        self.add_task(task)
        return task

    def get_pending_tasks(self):
        """Return tasks waiting for execution."""
        return [
            task
            for task in self.tasks
            if task.status == ExecutionStatus.PENDING
        ]

    def list_tasks(self):
        """Return all registered tasks in registration order."""
        return list(self.tasks)

    def reactivate_recoverable_tasks(self, recovered_task_ids=None):
        """
        Reactivate blocked tasks whose dependencies have recovered,
        succeeded, or are eligible for execution.

        Original failed task records remain unchanged.
        """

        recovered_ids = set(recovered_task_ids or [])

        successful_ids = {
            task.task_id
            for task in self.tasks
            if task.status == ExecutionStatus.SUCCESS
        }

        successful_ids.update(recovered_ids)

        pending_ids = {
            task.task_id
            for task in self.tasks
            if task.status == ExecutionStatus.PENDING
        }

        reactivated = []
        changed = True

        while changed:
            changed = False

            for task in self.tasks:
                if task.status != ExecutionStatus.BLOCKED:
                    continue

                metadata = getattr(task, "metadata", {}) or {}
                dependencies = metadata.get("dependencies", [])

                if not isinstance(dependencies, (list, tuple)):
                    raise ValueError(
                        f"Invalid dependencies for task {task.task_id}"
                    )

                if all(
                    dependency in successful_ids
                    or dependency in pending_ids
                    for dependency in dependencies
                ):
                    task.status = ExecutionStatus.PENDING
                    task.result = None

                    pending_ids.add(task.task_id)
                    reactivated.append(task.task_id)
                    changed = True

        return reactivated

    def update_status(
        self,
        task_id: str,
        status: ExecutionStatus,
        result=None,
    ):
        """Update task execution status."""

        for task in self.tasks:
            if task.task_id == task_id:
                task.status = status
                task.result = result
                break

    def all_completed(self):
        """Check whether all registered tasks finished successfully."""

        return all(
            task.status == ExecutionStatus.SUCCESS
            for task in self.tasks
        )

    def create_tasks_from_goal(self, goal: str):
        """Legacy fallback task creation."""

        task = RuntimeTask(
            task_id="task_001",
            description=goal,
        )

        self.add_task(task)
        return [task]
