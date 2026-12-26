
"""Pydantic schemas for user-owned custom agents."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

class CustomAgentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    role: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=5000)

    capabilities: list[dict[str, Any]] = Field(default_factory=list)
    allowed_tools: list[str] = Field(default_factory=list)
    input_contract: dict[str, Any] = Field(default_factory=dict)
    output_contract: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name", "role", "description")
    @classmethod
    def strip_required_strings(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field must not be empty.")
        return value

    @field_validator("allowed_tools")
    @classmethod
    def normalize_allowed_tools(cls, value: list[str]) -> list[str]:
        normalized = [tool.strip() for tool in value]

        if any(not tool for tool in normalized):
            raise ValueError("Allowed tool names must not be empty.")

        if len(normalized) != len(set(normalized)):
            raise ValueError("Allowed tool names must be unique.")

        return normalized


class CustomAgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    role: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, min_length=1, max_length=5000)

    capabilities: list[dict[str, Any]] | None = None
    allowed_tools: list[str] | None = None
    input_contract: dict[str, Any] | None = None
    output_contract: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None

    @field_validator("name", "role", "description")
    @classmethod
    def strip_optional_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None

        value = value.strip()
        if not value:
            raise ValueError("This field must not be empty.")

        return value

    @field_validator("allowed_tools")
    @classmethod
    def normalize_allowed_tools(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None

        normalized = [tool.strip() for tool in value]

        if any(not tool for tool in normalized):
            raise ValueError("Allowed tool names must not be empty.")

        if len(normalized) != len(set(normalized)):
            raise ValueError("Allowed tool names must be unique.")

        return normalized


class CustomAgentResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    role: str
    description: str
    capabilities: list[dict[str, Any]]
    allowed_tools: list[str]
    input_contract: dict[str, Any]
    output_contract: dict[str, Any]
    metadata: dict[str, Any] = Field(validation_alias="metadata_json")
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
