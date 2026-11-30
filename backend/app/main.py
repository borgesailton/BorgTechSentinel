from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.core.telemetry import TelemetryState, setup_telemetry, shutdown_telemetry


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    telemetry_state: TelemetryState = TelemetryState(enabled=False)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        shutdown_telemetry(telemetry_state)

    app = FastAPI(title="BorgTech Sentinel", version=cfg.app_version, lifespan=lifespan)
    telemetry_state = setup_telemetry(app, cfg)

    @app.get("/health", tags=["infra"])
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": cfg.app_version,
            "env": cfg.environment,
            "otel_enabled": cfg.otel_enabled,
        }

    app.include_router(v1_router)
    return app


app = create_app()
