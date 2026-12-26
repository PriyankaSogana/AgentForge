
"""Real PostgreSQL integration tests for AgentForge authentication."""

import os

import pytest
import pytest_asyncio

from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    async_sessionmaker,
    create_async_engine,
)

from app.main import app
from config.settings import settings
from database.base import Base
from database import models  # noqa: F401
from database.session import get_db


TEST_DATABASE_NAME = "agentforge_test"


def get_test_database_url() -> str:
    """Build and validate the dedicated PostgreSQL test URL."""

    configured_url = os.getenv("AGENTFORGE_TEST_DATABASE_URL")

    if configured_url:
        url = make_url(configured_url)
    else:
        url = make_url(settings.DATABASE_URL).set(
            database=TEST_DATABASE_NAME
        )

    if url.database != TEST_DATABASE_NAME:
        raise RuntimeError(
            "Integration tests refused to run: "
            f"expected database '{TEST_DATABASE_NAME}', "
            f"received '{url.database}'."
        )

    if url.get_backend_name() != "postgresql":
        raise RuntimeError(
            "Authentication integration tests require PostgreSQL."
        )

    return url.render_as_string(hide_password=False)


@pytest_asyncio.fixture
async def postgres_client():
    """Create an isolated PostgreSQL schema and API client per test."""

    database_url = get_test_database_url()

    engine = create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
    )

    session_factory = async_sessionmaker(
        bind=engine,
        expire_on_commit=False,
        autoflush=False,
    )

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    try:
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)

        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)

        await engine.dispose()


@pytest.mark.asyncio
async def test_register_user(postgres_client):
    response = await postgres_client.post(
        "/auth/register",
        json={
            "email": "register@example.com",
            "username": "register_user",
            "password": "StrongPassword123",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["access_token"]
    assert data["refresh_token"]
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "register@example.com"
    assert data["user"]["username"] == "register_user"
    assert "password_hash" not in data["user"]


@pytest.mark.asyncio
async def test_duplicate_registration_is_rejected(postgres_client):
    payload = {
        "email": "duplicate@example.com",
        "username": "duplicate_user",
        "password": "StrongPassword123",
    }

    first = await postgres_client.post(
        "/auth/register",
        json=payload,
    )

    second = await postgres_client.post(
        "/auth/register",
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_login_and_authenticated_profile(postgres_client):
    registration = await postgres_client.post(
        "/auth/register",
        json={
            "email": "login@example.com",
            "username": "login_user",
            "password": "StrongPassword123",
        },
    )

    assert registration.status_code == 201

    login = await postgres_client.post(
        "/auth/login",
        json={
            "email": "login@example.com",
            "password": "StrongPassword123",
        },
    )

    assert login.status_code == 200

    access_token = login.json()["access_token"]

    profile = await postgres_client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert profile.status_code == 200
    assert profile.json()["email"] == "login@example.com"
    assert profile.json()["username"] == "login_user"


@pytest.mark.asyncio
async def test_invalid_login_is_rejected(postgres_client):
    response = await postgres_client.post(
        "/auth/login",
        json={
            "email": "unknown@example.com",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_reuse_detection(
    postgres_client,
):
    registration = await postgres_client.post(
        "/auth/register",
        json={
            "email": "refresh@example.com",
            "username": "refresh_user",
            "password": "StrongPassword123",
        },
    )

    assert registration.status_code == 201

    original_refresh = registration.json()["refresh_token"]

    rotation = await postgres_client.post(
        "/auth/refresh",
        json={"refresh_token": original_refresh},
    )

    assert rotation.status_code == 200

    new_refresh = rotation.json()["refresh_token"]

    assert new_refresh != original_refresh

    # Reusing the old token must trigger family revocation.
    reuse = await postgres_client.post(
        "/auth/refresh",
        json={"refresh_token": original_refresh},
    )

    assert reuse.status_code == 401

    # The newly issued token belongs to the same revoked family.
    follow_up = await postgres_client.post(
        "/auth/refresh",
        json={"refresh_token": new_refresh},
    )

    assert follow_up.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(postgres_client):
    registration = await postgres_client.post(
        "/auth/register",
        json={
            "email": "logout@example.com",
            "username": "logout_user",
            "password": "StrongPassword123",
        },
    )

    assert registration.status_code == 201

    tokens = registration.json()
    access_token = tokens["access_token"]
    refresh_token = tokens["refresh_token"]

    headers = {
        "Authorization": f"Bearer {access_token}"
    }

    # Verify access token works before logout.
    profile_before = await postgres_client.get(
        "/auth/me",
        headers=headers,
    )
    assert profile_before.status_code == 200

    # Logout using both access and refresh tokens.
    logout = await postgres_client.post(
        "/auth/logout",
        json={"refresh_token": refresh_token},
        headers=headers,
    )

    assert logout.status_code == 200

    # Refresh token must no longer work.
    refresh = await postgres_client.post(
        "/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh.status_code == 401

    # Access token must be rejected immediately after logout.
    profile_after = await postgres_client.get(
        "/auth/me",
        headers=headers,
    )
    assert profile_after.status_code == 401


@pytest.mark.asyncio
async def test_profile_requires_authentication(postgres_client):
    response = await postgres_client.get("/auth/me")

    assert response.status_code == 401



# ---------------------------------------------------------------------------
# Custom Agent API integration tests
# ---------------------------------------------------------------------------


async def register_test_user(client, email: str, username: str) -> str:
    """Register a test user and return its access token."""

    response = await client.post(
        "/auth/register",
        json={
            "email": email,
            "username": username,
            "password": "StrongPassword123",
        },
    )

    assert response.status_code == 201, response.text
    return response.json()["access_token"]


def agent_payload(name: str = "Research Assistant") -> dict:
    return {
        "name": name,
        "role": "Researcher",
        "description": "Researches topics and summarizes findings.",
        "capabilities": [{"name": "web_research"}],
        "allowed_tools": ["search", "browser"],
        "input_contract": {"topic": "string"},
        "output_contract": {"summary": "string"},
        "metadata": {"version": 1},
    }


@pytest.mark.asyncio
async def test_custom_agent_full_crud_lifecycle(postgres_client):
    token = await register_test_user(
        postgres_client,
        "agent_crud@example.com",
        "agent_crud_user",
    )
    headers = {"Authorization": f"Bearer {token}"}

    # Create
    created = await postgres_client.post(
        "/agents",
        json=agent_payload(),
        headers=headers,
    )

    assert created.status_code == 201, created.text

    agent = created.json()
    agent_id = agent["id"]

    assert agent["name"] == "Research Assistant"
    assert agent["role"] == "Researcher"
    assert agent["metadata"] == {"version": 1}
    assert "user_id" in agent

    # List
    listed = await postgres_client.get("/agents", headers=headers)

    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == agent_id

    # Retrieve
    retrieved = await postgres_client.get(
        f"/agents/{agent_id}",
        headers=headers,
    )

    assert retrieved.status_code == 200
    assert retrieved.json()["id"] == agent_id

    # Update
    updated = await postgres_client.put(
        f"/agents/{agent_id}",
        json={
            "name": "Updated Research Assistant",
            "metadata": {"version": 2},
        },
        headers=headers,
    )

    assert updated.status_code == 200, updated.text
    assert updated.json()["name"] == "Updated Research Assistant"
    assert updated.json()["metadata"] == {"version": 2}

    # Delete
    deleted = await postgres_client.delete(
        f"/agents/{agent_id}",
        headers=headers,
    )

    assert deleted.status_code == 204

    # Confirm deletion
    missing = await postgres_client.get(
        f"/agents/{agent_id}",
        headers=headers,
    )

    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_custom_agents_are_isolated_between_users(postgres_client):
    token_a = await register_test_user(
        postgres_client,
        "agent_owner_a@example.com",
        "agent_owner_a",
    )
    token_b = await register_test_user(
        postgres_client,
        "agent_owner_b@example.com",
        "agent_owner_b",
    )

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    created = await postgres_client.post(
        "/agents",
        json=agent_payload("Private Agent"),
        headers=headers_a,
    )

    assert created.status_code == 201, created.text
    agent_id = created.json()["id"]

    # User B must not see User A's agent.
    list_b = await postgres_client.get("/agents", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json() == []

    # User B must not retrieve, update, or delete User A's agent.
    get_b = await postgres_client.get(
        f"/agents/{agent_id}",
        headers=headers_b,
    )
    assert get_b.status_code == 404

    update_b = await postgres_client.put(
        f"/agents/{agent_id}",
        json={"name": "Unauthorized Update"},
        headers=headers_b,
    )
    assert update_b.status_code == 404

    delete_b = await postgres_client.delete(
        f"/agents/{agent_id}",
        headers=headers_b,
    )
    assert delete_b.status_code == 404

    # User A's original agent must remain unchanged.
    get_a = await postgres_client.get(
        f"/agents/{agent_id}",
        headers=headers_a,
    )

    assert get_a.status_code == 200
    assert get_a.json()["name"] == "Private Agent"


@pytest.mark.asyncio
async def test_custom_agent_duplicate_name_is_case_insensitive(
    postgres_client,
):
    token = await register_test_user(
        postgres_client,
        "agent_duplicate@example.com",
        "agent_duplicate_user",
    )
    headers = {"Authorization": f"Bearer {token}"}

    first = await postgres_client.post(
        "/agents",
        json=agent_payload("Research Assistant"),
        headers=headers,
    )

    second = await postgres_client.post(
        "/agents",
        json=agent_payload("research assistant"),
        headers=headers,
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 409, second.text


@pytest.mark.asyncio
async def test_custom_agent_name_can_be_reused_by_another_user(
    postgres_client,
):
    token_a = await register_test_user(
        postgres_client,
        "agent_name_a@example.com",
        "agent_name_a",
    )
    token_b = await register_test_user(
        postgres_client,
        "agent_name_b@example.com",
        "agent_name_b",
    )

    first = await postgres_client.post(
        "/agents",
        json=agent_payload("Shared Name"),
        headers={"Authorization": f"Bearer {token_a}"},
    )

    second = await postgres_client.post(
        "/agents",
        json=agent_payload("Shared Name"),
        headers={"Authorization": f"Bearer {token_b}"},
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text


@pytest.mark.asyncio
async def test_custom_agent_endpoints_require_authentication(
    postgres_client,
):
    payload = agent_payload()

    create = await postgres_client.post("/agents", json=payload)
    listed = await postgres_client.get("/agents")
    retrieved = await postgres_client.get(
        "/agents/00000000-0000-0000-0000-000000000001"
    )
    updated = await postgres_client.put(
        "/agents/00000000-0000-0000-0000-000000000001",
        json={"name": "Unauthorized"},
    )
    deleted = await postgres_client.delete(
        "/agents/00000000-0000-0000-0000-000000000001"
    )

    assert create.status_code == 401
    assert listed.status_code == 401
    assert retrieved.status_code == 401
    assert updated.status_code == 401
    assert deleted.status_code == 401
