"""Authenticated, read-only Tools API."""

from fastapi import APIRouter, Depends

from api.auth.dependencies import get_current_user
from api.tools.schemas import (
    ToolCategoriesResponse,
    ToolListResponse,
    ToolResponse,
)
from api.tools.service import (
    get_registered_tool,
    list_registered_tools,
    list_tool_categories,
)

router = APIRouter(
    prefix="/tools",
    tags=["Tools"],
    dependencies=[Depends(get_current_user)],
)


@router.get("", response_model=ToolListResponse)
async def get_tools():
    """List all tools registered by the application."""

    tools = list_registered_tools()

    return {
        "total": len(tools),
        "tools": tools,
    }


@router.get("/categories", response_model=ToolCategoriesResponse)
async def get_tool_categories():
    """List registered tool categories."""

    categories = list_tool_categories()

    return {
        "total": len(categories),
        "categories": categories,
    }


@router.get("/{tool_name}", response_model=ToolResponse)
async def get_tool_details(tool_name: str):
    """Retrieve metadata for an individual registered tool."""

    return get_registered_tool(tool_name)
