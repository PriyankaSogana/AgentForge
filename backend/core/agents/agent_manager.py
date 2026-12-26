"""Coordinates specialist registration, routing and runtime execution."""
from typing import Any, Optional

from .agent_delegator import AgentDelegator
from .agent_executory import AgentExecutor
from .agent_registry import AgentRegistry
from .agent_template_loader import AgentTemplateLoader


class AgentManager:
    def __init__(
        self,
        runtime_engine: Any,
        registry: Optional[AgentRegistry] = None,
    ) -> None:
        self.registry = registry or AgentRegistry()
        AgentTemplateLoader().load(self.registry)
        self.delegator = AgentDelegator(self.registry)
        self.executor = AgentExecutor(runtime_engine)

    async def execute(self, task: Any):
        agent = self.delegator.delegate(task)
        if agent is None:
            raise RuntimeError(
                "No specialist supports this task. Add a matching capability or "
                "provide metadata['preferred_agent']."
            )
        return await self.executor.execute(agent, task)
