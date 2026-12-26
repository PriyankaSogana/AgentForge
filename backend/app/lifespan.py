
"""
AgentForge Application Lifespan.
"""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from sqlalchemy import text

from api.mission_control.service import MissionControlService
import api.mission_control.router as mission_router

from app.bootstrap import ApplicationBootstrap
from app.state import state

from config.settings import settings
from config.logging import configure_logging
from core.security import PermissionService
from database.session import AsyncSessionLocal
from core.container import (
    Container,
    DependencyType,
    create_logger,
)

from core.logging import LogManager

from core.registry import ToolRegistry

from core.providers import (
    ProviderManager,
    ProviderConfig,
)

from core.providers.provider_roles import ProviderRole

from core.memory import (
    MemoryManager,
    WorkingMemory,
    SessionMemory,
    LongTermMemory,
    KnowledgeMemory,
)

from core.memory.memory_types import MemoryType

from core.security import AuthenticationManager

from core.runtime import RuntimeManager

from core.agents import AgentManager

from core.planner import Planner

from services.memory_service import MemoryService

from database.engine import engine


logger = logging.getLogger(__name__)


async def _log_provider_health(provider_manager):
    """
    Check provider health in the background.

    Startup does not wait for external provider availability.
    """

    try:
        statuses = await provider_manager.health_status()

        for name, health in statuses.items():

            if not health.healthy:
                logger.warning(
                    "Provider '%s' is unhealthy: %s",
                    name,
                    health.message,
                )

            else:
                logger.info(
                    "Provider '%s' is healthy: %s",
                    name,
                    health.message,
                )

    except asyncio.CancelledError:
        raise

    except Exception:
        logger.exception(
            "Provider health check failed"
        )


@asynccontextmanager
async def lifespan(app: FastAPI):

    configure_logging()

    # ---------------------------------------------------------
    # Startup configuration validation
    # ---------------------------------------------------------

    problems = settings.startup_problems()

    if problems:

        if settings.is_production:
            raise RuntimeError(
                "Invalid production configuration: "
                + "; ".join(problems)
            )

        for problem in problems:
            logger.warning(
                "Configuration warning: %s",
                problem,
            )

    logger.info(
        "Starting AgentForge Framework..."
    )

    # ---------------------------------------------------------
    # Verify PostgreSQL connectivity
    # ---------------------------------------------------------

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        logger.info(
            "PostgreSQL database connection verified."
        )

    except Exception as exc:

        logger.exception(
            "PostgreSQL startup connectivity check failed."
        )

        await engine.dispose()

        raise RuntimeError(
            "AgentForge startup aborted: PostgreSQL is unavailable."
        ) from exc

    # ---------------------------------------------------------
    # Initialize core application components
    # ---------------------------------------------------------

    container = Container()

    bootstrap = ApplicationBootstrap()

    auth_manager = AuthenticationManager()

    log_manager = LogManager()

    container.register(
        DependencyType.CONFIG,
        settings,
    )

    container.register(
        DependencyType.LOGGER,
        create_logger(),
    )

    # ---------------------------------------------------------
    # Tool registry
    # ---------------------------------------------------------

    tool_registry = ToolRegistry()

    tool_registry.discover_tools()

    health = await tool_registry.health_status()

    log_manager.info(
        module="tool_registry",
        event="health_check",
        message="Tool health checked",
        health=health,
    )

    log_manager.info(
        module="tool_registry",
        event="discovery",
        message="Tools discovered",
        categories=tool_registry.list_categories(),
    )

    container.register(
        DependencyType.TOOL_REGISTRY,
        tool_registry,
    )

    # ---------------------------------------------------------
    # AI provider initialization
    # ---------------------------------------------------------

    provider_manager = ProviderManager()

    gemini_execution_config = ProviderConfig(
        name="gemini",
        model=settings.GEMINI_MODEL,
        api_key=settings.GEMINI_API_KEY,
        extra_params={
            "temperature": settings.GEMINI_TEMPERATURE,
            "max_output_tokens": settings.GEMINI_MAX_OUTPUT_TOKENS,
        },
    )

    gemini_selector_config = ProviderConfig(
        name="gemini",
        model=settings.GEMINI_MODEL,
        api_key=settings.GEMINI_API_KEY,
        extra_params={
            "temperature": settings.GEMINI_TEMPERATURE,
            "max_output_tokens": settings.GEMINI_MAX_OUTPUT_TOKENS,
        },
    )

    provider_manager.register_provider(
        "gemini",
        gemini_execution_config,
    )

    provider_manager.register_provider(
        "gemini_selector",
        gemini_selector_config,
    )

    # ---------------------------------------------------------
    # Capture Gemini instances for graceful shutdown
    # ---------------------------------------------------------

    gemini_providers = [
        provider_manager.providers["gemini"],
        provider_manager.providers["gemini_selector"],
    ]

    # ---------------------------------------------------------
    # Assign provider roles
    # ---------------------------------------------------------

    provider_manager.assign_role(
        ProviderRole.EXECUTOR,
        "gemini",
    )

    provider_manager.assign_role(
        ProviderRole.TOOL_SELECTOR,
        "gemini_selector",
    )

    container.register(
        DependencyType.PROVIDER,
        provider_manager,
    )

    # ---------------------------------------------------------
    # Mock provider: testing environment only
    # ---------------------------------------------------------

    # Never use mock output as a production fallback.
    # A missing or invalid Gemini API key must remain visible.

    if settings.is_testing:

        mock_config = ProviderConfig(
            name="mock",
            model="mock-model",
        )

        provider_manager.register_provider(
            "mock",
            mock_config,
        )

        provider_manager.set_fallback_provider(
            "mock"
        )

    # ---------------------------------------------------------
    # Memory initialization
    # ---------------------------------------------------------

    memory_manager = MemoryManager()

    working_memory = WorkingMemory()

    session_memory = SessionMemory()

    long_term_memory = LongTermMemory()

    knowledge_memory = KnowledgeMemory()

    memory_service = MemoryService(
        memory_manager
    )

    memory_manager.register_memory(
        MemoryType.WORKING,
        working_memory,
    )

    memory_manager.register_memory(
        MemoryType.SESSION,
        session_memory,
    )

    memory_manager.register_memory(
        MemoryType.LONG_TERM,
        long_term_memory,
    )

    memory_manager.register_memory(
        MemoryType.KNOWLEDGE,
        knowledge_memory,
    )

    await memory_manager.restore()

    container.register(
        DependencyType.MEMORY,
        memory_manager,
    )

    container.register(
        DependencyType.MEMORY_SERVICE,
        memory_service,
    )

    # ---------------------------------------------------------
    # Planner and runtime initialization
    # ---------------------------------------------------------

    planner = Planner()

    runtime_manager = RuntimeManager()

    permission_service = PermissionService(
        session_factory=AsyncSessionLocal,
    )

    container.register(
        DependencyType.PERMISSION_SERVICE,
        permission_service,
    )

    tool_selector_provider = (
        await provider_manager.get_provider_for_role(
            ProviderRole.TOOL_SELECTOR,
            require_healthy=False,
        )
    )

    executor_provider = (
        await provider_manager.get_provider_for_role(
            ProviderRole.EXECUTOR,
            require_healthy=False,
        )
    )

    runtime_manager.initialize(
        memory=memory_manager,
        provider=executor_provider,
        tool_provider=tool_selector_provider,
        tools=tool_registry,
        planner=planner,
        permission_service=permission_service,
    )

    container.register(
        DependencyType.RUNTIME,
        runtime_manager,
    )

    # ---------------------------------------------------------
    # Agent manager initialization
    # ---------------------------------------------------------

    agent_manager = AgentManager(
        runtime_engine=runtime_manager.runtime,
    )

    container.register(
        DependencyType.AGENT,
        agent_manager,
    )

    bootstrap.register(
        "agent",
        agent_manager,
    )

    bootstrap.register(
        "runtime",
        runtime_manager,
    )

    # ---------------------------------------------------------
    # Mission Control initialization
    # ---------------------------------------------------------

    mission_router.mission_service = MissionControlService(
        runtime=runtime_manager.runtime,
        queue=None,
        scheduler=None,
        analytics=None,
        event_manager=None,
        provider_manager=provider_manager,
    )

    # ---------------------------------------------------------
    # Authentication and service registration
    # ---------------------------------------------------------

    bootstrap.register(
        "memory",
        memory_manager,
    )

    bootstrap.register(
        "provider",
        provider_manager,
    )

    bootstrap.register(
        "tool_registry",
        tool_registry,
    )

    bootstrap.register(
        "planner",
        planner,
    )

    bootstrap.register(
        "memory_service",
        memory_service,
    )

    bootstrap.register(
        "auth",
        auth_manager,
    )

    container.register(
        DependencyType.AUTH,
        auth_manager,
    )

    bootstrap.register(
        "log_manager",
        log_manager,
    )

    container.register(
        DependencyType.LOG_MANAGER,
        log_manager,
    )

    # ---------------------------------------------------------
    # Start background provider health monitoring
    # ---------------------------------------------------------

    # This runs independently of application startup.
    # The Gemini provider itself caches health results.

    health_task = asyncio.create_task(
        _log_provider_health(provider_manager)
    )

    # ---------------------------------------------------------
    # Publish application state
    # ---------------------------------------------------------

    state.bootstrap = bootstrap

    state.container = container

    logger.info(
        "Configuration Loaded"
    )

    logger.info(
        "Logger Registered"
    )

    logger.info(
        "Core Services Registered"
    )

    logger.info(
        "AI Providers Registered"
    )

    logger.info(
        "AgentForge Framework Ready"
    )

    # ---------------------------------------------------------
    # Application running
    # ---------------------------------------------------------

    try:
        yield

    finally:

        # -----------------------------------------------------
        # Shutdown
        # -----------------------------------------------------

        logger.info(
            "Stopping AgentForge..."
        )

        # Stop and await background provider health monitoring.

        if health_task is not None:

            health_task.cancel()

            with suppress(asyncio.CancelledError):
                await health_task

        # -----------------------------------------------------
        # Close Gemini async SDK clients
        # -----------------------------------------------------

        # Two independent GeminiProvider instances were created:
        # one for execution and one for tool selection.

        for provider in gemini_providers:

            close = getattr(
                provider,
                "close",
                None,
            )

            if close is not None:

                try:
                    await close()

                    logger.info(
                        "Closed AI provider client: %s",
                        provider.name,
                    )

                except Exception:
                    logger.exception(
                        "Failed to close AI provider client: %s",
                        provider.name,
                    )

        # -----------------------------------------------------
        # Close memory persistence
        # -----------------------------------------------------

        try:
            memory_manager.persistence.close()

        except Exception:
            logger.exception(
                "Failed to close memory persistence."
            )

        # -----------------------------------------------------
        # Release PostgreSQL connections
        # -----------------------------------------------------

        try:
            await engine.dispose()

        except Exception:
            logger.exception(
                "Failed to dispose PostgreSQL engine."
            )

        # -----------------------------------------------------
        # Clear application state
        # -----------------------------------------------------

        state.bootstrap = None

        state.container = None

        mission_router.mission_service = None

        logger.info(
            "AgentForge shutdown completed."
        )
