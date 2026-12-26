"""Structured completion criteria for planned tasks."""

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class SuccessCriteria:
    description: str
    checks: List[str] = field(default_factory=list)
    required_evidence: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
