from fastapi import APIRouter

from api.health import router as health_router
from api.auth.router import router as auth_router
from api.agents.router import router as agents_router
from api.tools.router import router as tools_router
from api.workspace.router import router as workspace_router

api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router, prefix="/auth")
api_router.include_router(agents_router)
api_router.include_router(tools_router)
api_router.include_router(workspace_router)