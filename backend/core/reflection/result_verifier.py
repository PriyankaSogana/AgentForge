
"""Deterministic verification of workflow execution results."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class VerificationResult:
    success: bool
    verified: bool
    checks: list[dict[str, Any]] = field(default_factory=list)
    reason: str = ""


class ResultVerifier:
    """Verify execution state and required evidence without an LLM."""

    @staticmethod
    def _has_evidence(value: Any) -> bool:
        if value is None:
            return False
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, (list, tuple, dict, set)):
            return bool(value)
        return True

    def verify(self, tasks) -> VerificationResult:
        checks = []

        if not tasks:
            return VerificationResult(
                success=False,
                verified=False,
                reason="No executable tasks were supplied for verification.",
            )

        # Resolve retry ancestry so a successful later retry can supersede
        # earlier failed attempts belonging to the same original task.
        tasks_by_id = {task.task_id: task for task in tasks}

        def root_task_id(task):
            current = task
            visited = set()

            while True:
                if current.task_id in visited:
                    return current.task_id

                visited.add(current.task_id)
                metadata = getattr(current, "metadata", {}) or {}
                parent_id = metadata.get("retries_task_id")

                if not parent_id or parent_id not in tasks_by_id:
                    return current.task_id

                current = tasks_by_id[parent_id]

        successful_retry_roots = {
            root_task_id(task)
            for task in tasks
            if task.metadata.get("retries_task_id")
            and getattr(task.status, "value", task.status) == "success"
        }

        for task in tasks:
            status = getattr(task.status, "value", task.status)
            criteria = task.metadata.get("success_criteria", {})

            if not isinstance(criteria, dict):
                return VerificationResult(
                    success=False,
                    verified=False,
                    checks=checks,
                    reason=f"Invalid success criteria for {task.task_id}.",
                )

            superseded = (
                status != "success"
                and task.task_id in tasks_by_id
                and root_task_id(task) in successful_retry_roots
            )

            checks.append({
                "task_id": task.task_id,
                "check": "execution_status",
                "passed": status == "success" or superseded,
                "actual": status,
                "superseded_by_retry": superseded,
            })

            if superseded:
                continue

            if status != "success":
                checks.append({
                    "task_id": task.task_id,
                    "check": "required_evidence",
                    "passed": False,
                    "reason": "Task did not complete successfully.",
                })
                continue

            required = criteria.get(
                "required_evidence",
                ["execution_result"],
            )

            if (
                not isinstance(required, list)
                or any(not isinstance(item, str) for item in required)
            ):
                return VerificationResult(
                    success=False,
                    verified=False,
                    checks=checks,
                    reason=f"Invalid evidence configuration for {task.task_id}.",
                )

            for evidence_name in required:
                present = (
                    self._has_evidence(task.result)
                    if evidence_name == "execution_result"
                    else False
                )

                checks.append({
                    "task_id": task.task_id,
                    "check": evidence_name,
                    "passed": present,
                })

        passed = bool(checks) and all(
            item["passed"] for item in checks
        )

        return VerificationResult(
            success=passed,
            verified=passed,
            checks=checks,
            reason=(
                "Deterministic execution and evidence checks passed."
                if passed
                else "One or more execution or evidence checks failed."
            ),
        )
