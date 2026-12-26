
"""Database service for user-owned custom agents."""

from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import CustomAgent
from api.agents.schemas import CustomAgentCreate, CustomAgentUpdate


async def create_agent(
    db: AsyncSession,
    user_id: UUID,
    payload: CustomAgentCreate,
) -> CustomAgent:
    """Create a custom agent owned by the authenticated user."""

    data = payload.model_dump(exclude={"metadata"})

    agent = CustomAgent(
        user_id=user_id,
        **data,
        metadata_json=payload.metadata,
    )

    db.add(agent)
    await db.flush()
    await db.refresh(agent)

    return agent


async def list_agents(
    db: AsyncSession,
    user_id: UUID,
) -> list[CustomAgent]:
    """Return only agents belonging to the authenticated user."""

    result = await db.execute(
        select(CustomAgent)
        .where(CustomAgent.user_id == user_id)
        .order_by(CustomAgent.created_at.desc())
    )

    return list(result.scalars().all())


async def get_agent(
    db: AsyncSession,
    user_id: UUID,
    agent_id: UUID,
) -> CustomAgent:
    """Get an agent only if it belongs to the authenticated user."""

    result = await db.execute(
        select(CustomAgent).where(
            CustomAgent.id == agent_id,
            CustomAgent.user_id == user_id,
        )
    )

    agent = result.scalar_one_or_none()

    if agent is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agent not found.",
        )

    return agent


async def update_agent(
    db: AsyncSession,
    user_id: UUID,
    agent_id: UUID,
    payload: CustomAgentUpdate,
) -> CustomAgent:
    """Update an agent owned by the authenticated user."""

    agent = await get_agent(db, user_id, agent_id)

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one field must be provided.",
        )

    if any(value is None for value in updates.values()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fields cannot be null.",
        )

    for field, value in updates.items():
        if field == "metadata":
            agent.metadata_json = value
        else:
            setattr(agent, field, value)

    await db.flush()
    await db.refresh(agent)

    return agent


async def delete_agent(
    db: AsyncSession,
    user_id: UUID,
    agent_id: UUID,
) -> None:
    """Delete an agent only if it belongs to the authenticated user."""

    agent = await get_agent(db, user_id, agent_id)

    await db.delete(agent)
    await db.flush()
