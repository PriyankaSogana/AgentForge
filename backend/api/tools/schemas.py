"""Response schemas for the Tools API."""

from typing import Any

from pydantic import BaseModel, Field


class ToolResponse(BaseModel):
    name: str
    description: str
    category: str
    capabilities: list[str] = Field(default_factory=list)
    input_schema: dict[str, Any] = Field(default_factory=dict)


class ToolListResponse(BaseModel):
    total: int
    tools: list[ToolResponse]


class ToolCategoriesResponse(BaseModel):
    total: int
    categories: list[str]
