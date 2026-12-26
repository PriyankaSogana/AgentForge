"""In-memory registry for validated agent definitions."""
from typing import Dict, List, Optional

from .agent_types import Agent


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {}
        self._names: Dict[str, str] = {}

    def register(self, agent: Agent) -> Agent:
        if not isinstance(agent, Agent):
            raise TypeError("Only Agent instances can be registered.")
        key = agent.agent_id
        name_key = agent.name.casefold()
        if key in self._agents and self._agents[key] is not agent:
            raise ValueError(f"Agent ID already registered: {key}")
        existing_id = self._names.get(name_key)
        if existing_id and existing_id != key:
            raise ValueError(f"Agent name already registered: {agent.name}")
        self._agents[key] = agent
        self._names[name_key] = key
        return agent

    def get(self, identifier: str) -> Optional[Agent]:
        if identifier is None:
            return None
        key = str(identifier)
        agent = self._agents.get(key)
        if agent:
            return agent
        agent_id = self._names.get(key.casefold())
        return self._agents.get(agent_id) if agent_id else None

    def list_agents(self) -> List[str]:
        return [agent.name for agent in self._agents.values()]

    def all(self) -> List[Agent]:
        return list(self._agents.values())

    def unregister(self, identifier: str) -> Optional[Agent]:
        agent = self.get(identifier)
        if agent is None:
            return None
        self._agents.pop(agent.agent_id, None)
        self._names.pop(agent.name.casefold(), None)
        return agent

    def find_by_capability(self, capability: str) -> List[Agent]:
        wanted = str(capability or "").strip().casefold()
        if not wanted:
            return []
        return [
            agent for agent in self._agents.values()
            if any(item.name == wanted for item in agent.capabilities)
        ]
