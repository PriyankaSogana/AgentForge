"""User-owned knowledge, memory, workflows and execution history.

All data lives in the existing `memories` table, so no migration is needed.
"""

from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.auth.dependencies import get_current_user
from database.models import MemoryRecord, User
from database.session import get_db

router = APIRouter(prefix="/workspace", tags=["Workspace"])

Kind = Literal["knowledge", "memory", "workflow"]

# kind -> (memory_type, key prefix) for records created through this API
KINDS = {
    "knowledge": ("knowledge", "doc:"),
    "memory": ("long_term", "note:"),
    "workflow": ("workflow", "wf:"),
}


class ItemPayload(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=50_000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    steps: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value.strip()

    @field_validator("steps")
    @classmethod
    def clean_steps(cls, value: list[str]) -> list[str]:
        steps = [step.strip() for step in value if step.strip()]
        if any(len(step) > 2000 for step in steps):
            raise ValueError("each step must be at most 2000 characters")
        return steps


def _serialize(record: MemoryRecord) -> dict:
    return {
        "id": str(record.id),
        "key": record.memory_key,
        "type": record.memory_type,
        "value": record.value,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def _value(kind: str, payload: ItemPayload) -> dict:
    if kind == "workflow" and not payload.steps:
        raise HTTPException(422, detail="A workflow needs at least one step.")
    return payload.model_dump()


async def _owned(db: AsyncSession, user_id: UUID, item_id: UUID) -> MemoryRecord:
    record = await db.scalar(
        select(MemoryRecord).where(
            MemoryRecord.id == item_id,
            MemoryRecord.user_id == user_id,
        )
    )
    if record is None:
        raise HTTPException(404, detail="Item not found.")
    return record


@router.get("/history")
async def execution_history(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Past runs, newest first."""
    value = await db.scalar(
        select(MemoryRecord.value).where(
            MemoryRecord.user_id == user.id,
            MemoryRecord.memory_type == "session",
            MemoryRecord.memory_key == "execution_history",
        )
    )
    return list(reversed(value or []))


@router.get("/{kind}")
async def list_items(
    kind: Kind,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    memory_type, prefix = KINDS[kind]
    query = select(MemoryRecord).where(MemoryRecord.user_id == user.id)
    if kind == "memory":
        # Everything the agents remember, plus the user's own notes.
        query = query.where(MemoryRecord.memory_type != "workflow").where(
            ~MemoryRecord.memory_key.startswith("doc:")
        )
    else:
        query = query.where(
            MemoryRecord.memory_type == memory_type,
            MemoryRecord.memory_key.startswith(prefix),
        )
    records = await db.scalars(query.order_by(MemoryRecord.updated_at.desc()))
    return [_serialize(record) for record in records]


@router.post("/{kind}", status_code=status.HTTP_201_CREATED)
async def create_item(
    kind: Kind,
    payload: ItemPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    memory_type, prefix = KINDS[kind]
    record = MemoryRecord(
        user_id=user.id,
        memory_type=memory_type,
        memory_key=f"{prefix}{uuid4().hex}",
        value=_value(kind, payload),
        scope="user",
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _serialize(record)


@router.put("/{kind}/{item_id}")
async def update_item(
    kind: Kind,
    item_id: UUID,
    payload: ItemPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = await _owned(db, user.id, item_id)
    if not record.memory_key.startswith(KINDS[kind][1]):
        raise HTTPException(404, detail="Item not found.")
    record.value = _value(kind, payload)
    await db.commit()
    await db.refresh(record)
    return _serialize(record)


@router.delete("/{kind}/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    kind: Kind,
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = await _owned(db, user.id, item_id)
    # The memory view can remove agent memory too; other views only their own.
    if kind != "memory" and not record.memory_key.startswith(KINDS[kind][1]):
        raise HTTPException(404, detail="Item not found.")
    await db.delete(record)
    await db.commit()
