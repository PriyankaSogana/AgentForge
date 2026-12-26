"""Read-only service operations for registered tools."""

from typing import Any

from fastapi import HTTPException, status

from core.container import DependencyType, get_dependency


def get_tool_registry():
    """Retrieve the application-wide tool registry."""
    return get_dependency(DependencyType.TOOL_REGISTRY)


def list_registered_tools() -> list[dict[str, Any]]:
    """Return metadata for currently registered tools."""
    registry = get_tool_registry()
    return registry.get_tool_metadata()


def list_tool_categories() -> list[str]:
    """Return registered tool categories."""
    registry = get_tool_registry()
    return registry.list_categories()


def get_registered_tool(name: str) -> dict[str, Any]:
    """Return metadata for one registered tool."""

    registry = get_tool_registry()

    for tool in registry.get_tool_metadata():
        if tool["name"] == name:
            return tool

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Tool not found.",
    )
