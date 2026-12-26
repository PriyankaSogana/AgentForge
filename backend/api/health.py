"""
Health API.
"""

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from app.state import state
from config.settings import settings
from core.container import (
    get_dependency,
    DependencyType
)
from core.providers import (
    ProviderFactory,
    ProviderConfig
)

from core.base.base_types import ExecutionContext
router = APIRouter(
    tags=["Health"]
)

from core.providers import ProviderManager
from core.memory import MemoryType

@router.get("/")
async def root():

    return {

        "framework": settings.FRAMEWORK_NAME,

        "version": settings.VERSION,

        "status": "running"

    }


@router.get("/health")
async def health():

    return {

        "status": "healthy"

    }


@router.get("/version")
async def version():

    return {

        "version": settings.VERSION

    }


async def _readiness() -> dict:
    """
    Real readiness: provider health is probed (cached), and at
    least one tool must be registered.
    """

    if not state.container:

        return {
            "ready": False,
            "reasons": ["application container not initialised"],
            "providers": {},
            "tools": 0
        }

    reasons = []

    manager = get_dependency(
        DependencyType.PROVIDER
    )

    health = await manager.health_status()

    providers = {
        name: {
            "healthy": value.healthy,
            "message": value.message
        }
        for name, value in health.items()
    }

    if not providers or not all(
        item["healthy"] for item in providers.values()
    ):
        reasons.append("AI provider is not healthy")

    registry = get_dependency(
        DependencyType.TOOL_REGISTRY
    )

    tools = (
        registry.list_tools()
        if hasattr(registry, "list_tools")
        else []
    )

    if not tools:
        reasons.append("no tools registered")

    return {
        "ready": not reasons,
        "reasons": reasons,
        "providers": providers,
        "tools": len(tools)
    }


@router.get("/ready")
async def ready():

    report = await _readiness()

    return JSONResponse(
        status_code=200 if report["ready"] else 503,
        content=report
    )


@router.get("/status")
async def status():

    report = await _readiness()

    return {
        "framework": settings.FRAMEWORK_NAME,
        "environment": settings.ENVIRONMENT,
        "provider": settings.DEFAULT_PROVIDER,
        "status": (
            "ready" if report["ready"] else "degraded"
        ),
        "reasons": report["reasons"]
    }


@router.get("/container")
async def container_status():

    return {

        "container_initialized":
            state.container is not None

    }

@router.get("/services")
async def services():

    if not state.container:

        return {

            "status":"container_not_ready"

        }


    return {

        "configuration":
            state.container.exists(
                DependencyType.CONFIG
            ),

        "logger":
            state.container.exists(
                DependencyType.LOGGER
            ),

        "provider":
            state.container.exists(
                DependencyType.PROVIDER
            ),

        "tool_registry":
            state.container.exists(
                DependencyType.TOOL_REGISTRY
            ),

        "runtime":
            state.container.exists(
                DependencyType.RUNTIME
            ),

        "memory":
            state.container.exists(
                DependencyType.MEMORY
            ),

        "memory_service":
            state.container.exists(
                DependencyType.MEMORY_SERVICE
            )

    }



@router.get("/providers")
async def providers():

    manager = get_dependency(
        DependencyType.PROVIDER
    )


    return manager.status()


@router.get("/provider-health")
async def provider_health():

    manager = get_dependency(
        DependencyType.PROVIDER
    )


    status = await manager.health_status()


    return {

        name:{
            "healthy":value.healthy,
            "message":value.message
        }

        for name,value in status.items()

    }


@router.get("/memory")
async def memory_status():


    manager = get_dependency(

        DependencyType.MEMORY

    )


    return {

        "available_memories":
            manager.available_memories()

    }

@router.get("/memory-details")
async def memory_details():

    manager = get_dependency(
        DependencyType.MEMORY
    )


    return {

        "available_memories":
            manager.available_memories()

    }



@router.get("/runtime")
async def runtime_status():


    manager = get_dependency(

        DependencyType.RUNTIME

    )


    return {

        "runtime":

            manager.runtime is not None

    }