"""Tests for the authenticated, read-only Tools API."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from api.auth.dependencies import get_current_user
from api.tools import service as tools_service


@pytest.fixture
def tools_client(monkeypatch):
    """Create an authenticated client with an isolated fake registry."""

    registry = SimpleNamespace(
        get_tool_metadata=lambda: [
            {
                "name": "calculator",
                "description": "Performs arithmetic calculations.",
                "category": "utility",
                "capabilities": ["addition", "subtraction"],
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "expression": {"type": "string"}
                    },
                },
            },
            {
                "name": "web_search",
                "description": "Searches the web.",
                "category": "research",
                "capabilities": ["search"],
                "input_schema": {"type": "object"},
            },
        ],
        list_categories=lambda: ["utility", "research"],
    )

    monkeypatch.setattr(
        tools_service,
        "get_tool_registry",
        lambda: registry,
    )

    app.dependency_overrides[get_current_user] = lambda: (
        SimpleNamespace(id=uuid4(), username="tools_test_user")
    )

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_list_tools(tools_client):
    response = tools_client.get("/tools")

    assert response.status_code == 200

    body = response.json()
    assert body["total"] == 2
    assert body["tools"][0]["name"] == "calculator"
    assert body["tools"][0]["category"] == "utility"
    assert body["tools"][0]["capabilities"] == [
        "addition",
        "subtraction",
    ]


def test_list_tool_categories(tools_client):
    response = tools_client.get("/tools/categories")

    assert response.status_code == 200
    assert response.json() == {
        "total": 2,
        "categories": ["utility", "research"],
    }


def test_get_tool_details(tools_client):
    response = tools_client.get("/tools/calculator")

    assert response.status_code == 200

    body = response.json()
    assert body["name"] == "calculator"
    assert body["description"] == "Performs arithmetic calculations."
    assert body["input_schema"]["properties"]["expression"]["type"] == "string"


def test_unknown_tool_returns_404(tools_client):
    response = tools_client.get("/tools/nonexistent")

    assert response.status_code == 404
    assert response.json()["detail"] == "Tool not found."


def test_tools_require_authentication(tools_client):
    # Temporarily remove the test identity override.
    override = app.dependency_overrides.pop(get_current_user, None)

    try:
        response = tools_client.get("/tools")
    finally:
        if override is not None:
            app.dependency_overrides[get_current_user] = override

    assert response.status_code == 401
