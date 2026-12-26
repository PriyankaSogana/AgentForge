"""Typed definitions for AgentForge specialist agents.

Agent definitions describe routing and policy metadata. They do not grant tool
permissions; all tool access remains enforced by RuntimeEngine/ToolExecutor.
"""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence
from uuid import uuid4


class AgentStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True)
class AgentCapability:
    name: str
    description: str = ""

    def __post_init__(self) -> None:
        normalized = self.name.strip().lower()
        if not normalized:
            raise ValueError("Capability name cannot be empty.")
        object.__setattr__(self, "name", normalized)


@dataclass
class Agent:
    agent_id: str
    name: str
    role: str
    description: str
    capabilities: List[AgentCapability] = field(default_factory=list)
    status: AgentStatus = AgentStatus.IDLE
    metadata: Dict[str, Any] = field(default_factory=dict)
    allowed_tools: Sequence[str] = field(default_factory=tuple)
    required_permissions: Sequence[str] = field(default_factory=tuple)
    input_contract: Mapping[str, Any] = field(default_factory=dict)
    output_contract: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.agent_id = str(self.agent_id or uuid4())
        self.name = self.name.strip()
        self.role = self.role.strip()
        self.description = self.description.strip()
        if not self.name or not self.role or not self.description:
            raise ValueError("Agent name, role and description are required.")
        self.capabilities = [
            item if isinstance(item, AgentCapability) else AgentCapability(str(item))
            for item in self.capabilities
        ]
        self.allowed_tools = tuple(str(x).strip() for x in self.allowed_tools if str(x).strip())
        self.required_permissions = tuple(
            str(x).strip() for x in self.required_permissions if str(x).strip()
        )
        self.metadata = dict(self.metadata or {})
        self.input_contract = dict(self.input_contract or {})
        self.output_contract = dict(self.output_contract or {})


@dataclass
class AgentTask:
    """Adapter task accepted by RuntimeEngine.execute()."""
    task_id: str
    goal: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.task_id = str(self.task_id or uuid4())
        self.goal = str(self.goal or "").strip()
        self.metadata = dict(self.metadata or {})
        if not self.goal:
            raise ValueError("Task goal cannot be empty.")
