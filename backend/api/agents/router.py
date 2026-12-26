
"""API routes for user-owned custom agents."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.agents.schemas import (
    CustomAgentCreate,
    CustomAgentResponse,
    CustomAgentUpdate,
)
from api.agents.service import (
    create_agent,
    delete_agent,
    get_agent,
    list_agents,
    update_agent,
)
from api.auth.dependencies import get_current_user
from database.models import User
from database.session import get_db


router = APIRouter(
    prefix="/agents",
    tags=["Custom Agents"],
)


@router.post(
    "",
    response_model=CustomAgentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_custom_agent(
    payload: CustomAgentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        agent = await create_agent(
            db=db,
            user_id=current_user.id,
            payload=payload,
        )
        await db.commit()
        await db.refresh(agent)
        return agent

    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An agent with this name already exists.",
        ) from exc


@router.get(
    "",
    response_model=list[CustomAgentResponse],
)
async def get_custom_agents(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await list_agents(
        db=db,
        user_id=current_user.id,
    )


@router.get(
    "/{agent_id}",
    response_model=CustomAgentResponse,
)
async def get_custom_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_agent(
        db=db,
        user_id=current_user.id,
        agent_id=agent_id,
    )


@router.put(
    "/{agent_id}",
    response_model=CustomAgentResponse,
)
async def update_custom_agent(
    agent_id: UUID,
    payload: CustomAgentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        agent = await update_agent(
            db=db,
            user_id=current_user.id,
            agent_id=agent_id,
            payload=payload,
        )
        await db.commit()
        await db.refresh(agent)
        return agent

    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An agent with this name already exists.",
        ) from exc


@router.delete(
    "/{agent_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_custom_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await delete_agent(
        db=db,
        user_id=current_user.id,
        agent_id=agent_id,
    )
    await db.commit()
    return None
