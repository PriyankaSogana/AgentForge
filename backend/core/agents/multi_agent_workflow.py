"""Dependency-conscious multi-agent workflow adapter.

The canonical scheduler remains WorkflowRunner. This adapter processes the
workflow's declared steps in order and delegates each step through AgentManager;
it does not create dispatcher tasks or bypass runtime authorization.
"""
from typing import Any, Dict, List

from .agent_manager import AgentManager


class MultiAgentWorkflow:
    def __init__(self, runtime_engine: Any) -> None:
        self.agent_manager = AgentManager(runtime_engine)

    async def execute(self, workflow: Any, context: Any = None) -> List[Dict[str, Any]]:
        steps = getattr(workflow, "steps", None)
        if steps is None:
            raise ValueError("Workflow must expose a steps collection.")

        results: List[Dict[str, Any]] = []
        completed = set()
        for index, step in enumerate(steps):
            step_id = str(getattr(step, "step_id", None) or getattr(step, "task_id", None) or index)
            dependencies = list(getattr(step, "dependencies", []) or [])
            unresolved = [dep for dep in dependencies if str(dep) not in completed]
            if unresolved:
                raise RuntimeError(
                    f"Workflow step {step_id} has unmet dependencies: {unresolved}"
                )
            description = (
                getattr(step, "description", None)
                or getattr(step, "goal", None)
                or getattr(step, "name", None)
            )
            if not isinstance(description, str) or not description.strip():
                raise ValueError(f"Workflow step {step_id} has no description.")

            task = {
                "task_id": step_id,
                "goal": description,
                "metadata": {
                    "workflow_step_id": step_id,
                    "workflow_context_present": context is not None,
                },
            }
            # AgentExecutor accepts task-like objects; use a lightweight object
            # rather than constructing dispatcher tasks outside WorkflowRunner.
            from types import SimpleNamespace
            task_object = SimpleNamespace(**task)
            result = await self.agent_manager.execute(task_object)
            results.append({
                "step": getattr(step, "name", None) or step_id,
                "step_id": step_id,
                "agent": result.get("agent"),
                "result": result,
            })
            completed.add(step_id)
        return results
