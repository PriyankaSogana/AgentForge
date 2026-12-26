"""
AgentForge Application Entry Point.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.lifespan import lifespan

from api.router import api_router

from config.settings import settings
from api.runtime import router as runtime_router
from api.mission_control.router import (
    router as mission_router
)

from api.mission_control.websocket import (
    router as websocket_router
)


def configure_cors(application: FastAPI, cfg) -> None:
    """
    CORS is driven entirely by environment configuration
    (CORS_ORIGINS / CORS_ORIGIN_REGEX). Nothing is hardcoded.
    """

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_origin_regex=cfg.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=[
            "GET",
            "POST",
            "PUT",
            "PATCH",
            "DELETE",
            "OPTIONS"
        ],
        allow_headers=[
            "Authorization",
            "Content-Type"
        ],
    )


app = FastAPI(
    title=settings.FRAMEWORK_NAME,
    version=settings.VERSION,
    description=settings.DESCRIPTION,
    lifespan=lifespan
)


# ---------------------------------
# CORS Configuration
# ---------------------------------

configure_cors(app, settings)


# ---------------------------------
# API Routers
# ---------------------------------

app.include_router(
    api_router
)

app.include_router(
    runtime_router
)

app.include_router(
    mission_router
)

app.include_router(
    websocket_router
)