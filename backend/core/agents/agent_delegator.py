"""Deterministic task-to-specialist routing."""
from typing import Any, Optional

from .agent_registry import AgentRegistry
from .agent_types import Agent


class AgentDelegator:
    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry
        # More specific engineering intents are checked before generic
        # analysis/writing intents so code tasks do not route to those agents.
        self._rules = (
            ((
                "debug", "fix bug", "bug fix", "refactor", "implement code",
                "write code", "source code", "codebase", "code review",
                "unit test", "integration test", "stack trace", "exception",
                "compile error", "type error", "developer task",
            ), "developer"),

            ((
                "research", "investigate", "find information", "background",
            ), "knowledge_synthesis"),

            ((
                "read document", "pdf", "docx", "markdown", "extract",
                "parse document", "document analysis", "read file",
            ), "document_intelligence"),

            ((
                "calculate", "calculation", "compute", "numerical", "statistics",
            ), "calculation"),

            ((
                "analy", "compare", "insight", "trend", "dataset", "data", "csv", "json",
            ), "analysis"),

            ((
                "review", "verify", "validate", "quality", "check",
            ), "review"),

            ((
                "write", "draft", "report", "summarize", "document generation",
            ), "writing"),
        )

    @staticmethod
    def _description(task: Any) -> str:
        if isinstance(task, str):
            return task.strip()
        for attribute in ("goal", "description", "task_description"):
            value = getattr(task, attribute, None)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    def delegate(self, task: Any) -> Optional[Agent]:
        metadata = getattr(task, "metadata", {}) or {}
        preferred = metadata.get("preferred_agent") if isinstance(metadata, dict) else None
        if preferred:
            selected = self.registry.get(str(preferred))
            if selected:
                return selected

        description = self._description(task).casefold()
        if not description:
            return None

        for keywords, capability in self._rules:
            if any(keyword in description for keyword in keywords):
                matches = self.registry.find_by_capability(capability)
                if matches:
                    return matches[0]
        return None
