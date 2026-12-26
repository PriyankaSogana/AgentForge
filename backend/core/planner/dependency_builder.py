"""Validate and expose the planned task dependency graph."""

from typing import List

from core.planner import PlannedTask, TaskDependency


class DependencyBuilder:
    def build(self, tasks: List[PlannedTask]) -> List[TaskDependency]:
        by_id = {task.task_id: task for task in tasks}

        if len(by_id) != len(tasks):
            raise ValueError("Plan contains duplicate task IDs")

        dependencies = []

        for task in tasks:
            if len(task.dependencies) != len(set(task.dependencies)):
                raise ValueError(
                    f"Task {task.task_id} contains duplicate dependencies"
                )

            for dependency_id in task.dependencies:
                if dependency_id not in by_id:
                    raise ValueError(
                        f"Task {task.task_id} references missing dependency "
                        f"{dependency_id}"
                    )

                if dependency_id == task.task_id:
                    raise ValueError(
                        f"Task {task.task_id} cannot depend on itself"
                    )

                dependencies.append(
                    TaskDependency(
                        task_id=task.task_id,
                        depends_on=dependency_id,
                    )
                )

        # Detect cycles using depth-first traversal.
        visiting = set()
        visited = set()

        def visit(task_id):
            if task_id in visiting:
                raise ValueError("Plan contains a dependency cycle")

            if task_id in visited:
                return

            visiting.add(task_id)

            for dependency_id in by_id[task_id].dependencies:
                visit(dependency_id)

            visiting.remove(task_id)
            visited.add(task_id)

        for task_id in by_id:
            visit(task_id)

        return dependencies
