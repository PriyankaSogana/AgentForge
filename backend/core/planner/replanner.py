
"""AgentForge Replanner.

Creates validated recovery tasks while preserving the original task's
success criteria and prerequisite dependencies.
"""

from core.planner import ReplanResult, PlannedTask


class Replanner:
    """Creates alternative execution paths."""

    def replan(self, request) -> ReplanResult:
        failed_task_id = getattr(request, "failed_task_id", None)
        reason = getattr(request, "reason", None)
        metadata = getattr(request, "metadata", {}) or {}

        if not isinstance(failed_task_id, str) or not failed_task_id.strip():
            return ReplanResult(
                success=False,
                explanation="A valid failed task ID is required.",
            )

        if not isinstance(reason, str) or not reason.strip():
            return ReplanResult(
                success=False,
                explanation="A failure reason is required.",
            )

        if not isinstance(metadata, dict):
            return ReplanResult(
                success=False,
                explanation="Retry metadata must be an object.",
            )

        dependencies = metadata.get("dependencies", [])
        if (
            not isinstance(dependencies, list)
            or any(not isinstance(item, str) or not item.strip()
                   for item in dependencies)
            or failed_task_id in dependencies
        ):
            return ReplanResult(
                success=False,
                explanation="Retry dependencies are invalid.",
            )

        retry_number = metadata.get("retry_number", 1)
        if not isinstance(retry_number, int) or isinstance(retry_number, bool) or retry_number < 1:
            return ReplanResult(
                success=False,
                explanation="Retry number must be a positive integer.",
            )

        retry_metadata = {
            "retries_task_id": failed_task_id,
            "retry_number": retry_number,
            "success_criteria": metadata.get("success_criteria", {}),
        }

        return ReplanResult(
            success=True,
            new_tasks=[
                PlannedTask(
                    task_id=f"retry_{failed_task_id}_{retry_number}",
                    description=self.generate_alternative(reason),
                    priority=1,
                    dependencies=list(dependencies),
                    metadata=retry_metadata,
                )
            ],
            explanation=f"Generated recovery task for {failed_task_id}.",
        )

    @staticmethod
    def generate_alternative(reason):
        return f"""
Retry the failed task with an improved strategy.

Previous failure reason:
{reason}

Analyze the previous failure, avoid repeating the same approach,
and attempt a better solution. Preserve the original task's objective
and success criteria. Return concrete execution evidence.
"""
