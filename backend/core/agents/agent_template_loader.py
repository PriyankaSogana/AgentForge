"""Loads built-in specialist definitions."""
from .agent_registry import AgentRegistry
from .templates import (
    analyst_agent,
    developer_agent,
    document_agent,
    research_agent,
    reviewer_agent,
    writer_agent,
)


class AgentTemplateLoader:
    def load(self, registry: AgentRegistry) -> AgentRegistry:
        for module in (
            research_agent,
            document_agent,
            analyst_agent,
            developer_agent,
            writer_agent,
            reviewer_agent,
        ):
            registry.register(module.create())
        return registry
