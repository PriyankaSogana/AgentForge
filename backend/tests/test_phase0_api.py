
"""
Phase 0: application-level behaviour (boot, health, gating, honesty).
Runs with ENVIRONMENT=testing and NO provider key (see conftest.py).
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from api.auth.dependencies import get_current_user
from config.settings import Settings, settings


@pytest.fixture(scope="module")
def client():
    # Test-only identity. Authentication itself is tested separately
    # by the PostgreSQL integration tests.
    app.dependency_overrides[get_current_user] = lambda: (
        SimpleNamespace(
            id=uuid4(),
            username="phase0_test_user",
        )
    )

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.pop(get_current_user, None)


# ---------------------------------------------------------------
# Boot / health
# ---------------------------------------------------------------

def test_app_boots_and_reports_provider_unhealthy_without_key(client):
    health = client.get("/provider-health").json()

    assert health["gemini"]["healthy"] is False
    assert "GEMINI_API_KEY" in health["gemini"]["message"]


def test_ready_is_503_when_provider_unhealthy(client):
    response = client.get("/ready")

    assert response.status_code == 503

    body = response.json()

    assert body["ready"] is False
    assert any("provider" in r for r in body["reasons"])


def test_status_is_degraded_not_ready(client):
    assert client.get("/status").json()["status"] == "degraded"


def test_runtime_health_reflects_provider_health(client):
    body = client.get("/runtime/health").json()

    assert body["provider"] is False
    assert body["healthy"] is False


def test_liveness_endpoint_still_available(client):
    assert client.get("/health").status_code == 200


# ---------------------------------------------------------------
# Unauthenticated debug / demo endpoints are gone
# ---------------------------------------------------------------

@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/gemini-test"),
        ("GET", "/dependency-test"),
        ("POST", "/memory/store"),
        ("GET", "/memory/get"),
    ],
)
def test_debug_endpoints_removed(client, method, path):
    assert client.request(method, path).status_code == 404


# ---------------------------------------------------------------
# Runtime execution authentication and validation
# ---------------------------------------------------------------

def test_execute_requires_authentication_regardless_of_old_flag(
    client, monkeypatch
):
    monkeypatch.setattr(
        settings,
        "ALLOW_UNAUTHENTICATED_EXECUTE",
        False,
    )

    override = app.dependency_overrides.pop(
        get_current_user,
        None,
    )

    try:
        response = client.post(
            "/runtime/execute",
            params={"goal": "hello"},
        )
    finally:
        if override is not None:
            app.dependency_overrides[get_current_user] = override

    assert response.status_code == 401


def test_execute_rejects_empty_and_oversized_goal(client):
    assert client.post(
        "/runtime/execute",
        params={"goal": "   "},
    ).status_code == 422

    assert client.post(
        "/runtime/execute",
        params={"goal": "x" * 4001},
    ).status_code == 422


def test_execute_without_provider_reports_failure_not_success(client):
    response = client.post(
        "/runtime/execute",
        params={"goal": "Calculate 15 percent of 800"},
    )

    assert response.status_code == 200

    body = response.json()

    assert body["success"] is False
    assert body["data"]["status"] == "failed"
    assert body["error"]


def test_execute_generates_unique_task_ids(client):
    first = client.post(
        "/runtime/execute",
        params={"goal": "a"},
    ).json()["data"]["task_id"]

    second = client.post(
        "/runtime/execute",
        params={"goal": "a"},
    ).json()["data"]["task_id"]

    assert first != second
    assert first != "task_001"


def test_unauthenticated_execute_default_by_environment():
    assert Settings(
        ENVIRONMENT="development",
        ALLOW_UNAUTHENTICATED_EXECUTE=None,
        _env_file=None,
    ).unauthenticated_execute_enabled is True

    assert Settings(
        ENVIRONMENT="production",
        ALLOW_UNAUTHENTICATED_EXECUTE=None,
        _env_file=None,
    ).unauthenticated_execute_enabled is False

    assert Settings(
        ENVIRONMENT="production",
        ALLOW_UNAUTHENTICATED_EXECUTE=True,
        _env_file=None,
    ).unauthenticated_execute_enabled is True


# ---------------------------------------------------------------
# Mission Control
# ---------------------------------------------------------------

@pytest.mark.parametrize(
    "path",
    [
        "/mission-control/dashboard",
        "/mission-control/runtime",
        "/mission-control/queue",
        "/mission-control/scheduler",
        "/mission-control/analytics",
        "/mission-control/health",
    ],
)
def test_mission_control_endpoints_work(client, path):
    response = client.get(path)

    assert response.status_code == 200

    body = response.json()

    assert body.get("status") != "not_initialized"
    assert body["success"] is True
