
"""Runtime execution API."""

from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from api import ApiResponse
from api.auth.dependencies import get_current_user
from config.settings import settings
from core.container import get_dependency, DependencyType
from core.runtime import AgentTask, RuntimeHealthChecker
from database.models import User


MAX_GOAL_LENGTH = 4000

router = APIRouter(
    prefix="/runtime",
    tags=["Runtime"],
)


@router.post("/execute")
async def execute_agent(
    goal: str,
    current_user: User = Depends(get_current_user),
):
    """Execute a task for an authenticated user."""

    goal = goal.strip()

    if not goal:
        raise HTTPException(
            status_code=422,
            detail="goal must not be empty",
        )

    if len(goal) > MAX_GOAL_LENGTH:
        raise HTTPException(
            status_code=422,
            detail=f"goal must be at most {MAX_GOAL_LENGTH} characters",
        )

    runtime_manager = get_dependency(
        DependencyType.RUNTIME
    )

    # A separate runtime engine is created for every execution.
    runtime = runtime_manager.create_runtime(
    user_id=str(current_user.id)
)

    task = AgentTask(
        task_id=f"task_{uuid4().hex}",
        goal=goal,
        metadata={
            "user_id": str(current_user.id),
        },
    )

    result = await runtime.execute(task)

    succeeded = result.get("status") == "completed"

    error = None

    if not succeeded:
        error = (
            result.get("error")
            or (result.get("reflection") or {}).get("reason")
            or "Task did not complete successfully"
        )

    return ApiResponse(
        success=succeeded,
        data=result,
        error=error,
    ).to_dict()


@router.get("/health")
async def runtime_health():

    runtime_manager = get_dependency(
        DependencyType.RUNTIME
    )

    runtime = runtime_manager.get_runtime()

    checker = RuntimeHealthChecker(runtime)

    result = await checker.check()

    provider_manager = get_dependency(
        DependencyType.PROVIDER
    )

    statuses = await provider_manager.health_status()

    provider_ok = bool(statuses) and all(
        item.healthy
        for item in statuses.values()
    )

    result["provider"] = bool(
        result.get("provider", True)
    ) and provider_ok

    result["healthy"] = bool(
        result.get("healthy", True)
    ) and provider_ok

    return result


@router.get("/planner")
async def planner_status():

    runtime_manager = get_dependency(
        DependencyType.RUNTIME
    )

    runtime = runtime_manager.get_runtime()

    return {
        "planner_enabled": runtime.planner is not None
    }
