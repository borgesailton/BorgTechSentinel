from fastapi import APIRouter

from app.core.config import get_settings
from app.modules.simulador.router import router as simulador_router

router = APIRouter(prefix="/api/v1")
router.include_router(simulador_router)


@router.get("/hello", tags=["core"])
def hello() -> dict[str, str]:
    s = get_settings()
    return {
        "message": "BorgTech Sentinel online",
        "version": s.app_version,
        "env": s.environment,
    }
