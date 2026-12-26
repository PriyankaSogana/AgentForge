"""Thin adapter to the existing RuntimeEngine.

This class does not execute tools itself and does not bypass runtime policy.
"""
from typing import Any, Dict

from .agent_types import Agent, AgentTask


class AgentExecutor:
    def __init__(self, runtime_engine: Any) -> None:
        if runtime_engine is None or not callable(getattr(runtime_engine, "execute", None)):
            raise TypeError("A RuntimeEngine exposing async execute(task) is required.")
        self.runtime_engine = runtime_engine

    async def execute(self, agent: Agent, task: Any) -> Dict[str, Any]:
        goal = task if isinstance(task, str) else (
            getattr(task, "goal", None)
            or getattr(task, "description", None)
            or getattr(task, "task_description", None)
        )
        if not isinstance(goal, str) or not goal.strip():
            raise ValueError("Task must provide a non-empty goal or description.")

        metadata = dict(getattr(task, "metadata", {}) or {})
        metadata.update({
            "agent": agent.name,
            "agent_role": agent.role,
            "agent_id": agent.agent_id,
            "agent_capabilities": [item.name for item in agent.capabilities],
            "agent_allowed_tools": list(agent.allowed_tools),
            "agent_required_permissions": list(agent.required_permissions),
        })
        # Agent allowlists are descriptive routing metadata only. Runtime
        # permissions remain authoritative and are never expanded here.
        runtime_task = AgentTask(
            task_id=str(getattr(task, "task_id", "") or ""),
            goal=goal,
            metadata=metadata,
        )
        result = await self.runtime_engine.execute(runtime_task)
        if not isinstance(result, dict):
            raise TypeError("RuntimeEngine.execute() must return a result dictionary.")
        result.setdefault("agent", agent.name)
        result.setdefault("agent_role", agent.role)
        return result

    async def execute_many(self, agent: Agent, tasks: Any):
        results = []
        for task in tasks:
            results.append(await self.execute(agent, task))
        return results
