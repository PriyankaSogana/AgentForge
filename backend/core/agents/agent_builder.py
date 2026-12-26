"""Validated builder for specialist-agent definitions."""
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence
from uuid import uuid4

from .agent_types import Agent, AgentCapability


class AgentBuilder:
    def create_agent(
        self,
        *,
        name: str,
        role: str,
        description: str,
        capabilities: Iterable[Any],
        agent_id: Optional[str] = None,
        metadata: Optional[Mapping[str, Any]] = None,
        allowed_tools: Sequence[str] = (),
        required_permissions: Sequence[str] = (),
        input_contract: Optional[Mapping[str, Any]] = None,
        output_contract: Optional[Mapping[str, Any]] = None,
    ) -> Agent:
        parsed_capabilities = [
            item if isinstance(item, AgentCapability) else AgentCapability(str(item))
            for item in capabilities
        ]
        names = [item.name for item in parsed_capabilities]
        if len(names) != len(set(names)):
            raise ValueError("Agent capabilities must be unique.")
        return Agent(
            agent_id=agent_id or str(uuid4()),
            name=name,
            role=role,
            description=description,
            capabilities=parsed_capabilities,
            metadata=dict(metadata or {}),
            allowed_tools=tuple(allowed_tools),
            required_permissions=tuple(required_permissions),
            input_contract=dict(input_contract or {}),
            output_contract=dict(output_contract or {}),
        )
