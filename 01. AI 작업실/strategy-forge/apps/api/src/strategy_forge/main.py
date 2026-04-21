"""FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from strategy_forge import __version__
from strategy_forge.api.events import router as events_router
from strategy_forge.api.hello import router as hello_router
from strategy_forge.api.reports import router as reports_router
from strategy_forge.api.sessions import router as sessions_router
from strategy_forge.config import get_settings
from strategy_forge.db.session import create_all
from strategy_forge.logging_setup import configure_logging, get_logger


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201 — FastAPI signature
    await create_all()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    logger = get_logger("strategy_forge.main")

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Multi-agent new business strategy review system.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            f"http://localhost:{settings.web_port}",
            f"http://127.0.0.1:{settings.web_port}",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if settings.storage_backend == "local":
        Path(settings.storage_local_path).mkdir(parents=True, exist_ok=True)

    @app.get("/health")
    async def health() -> dict[str, object]:
        # Re-read settings each request so .env edits + reload are reflected.
        current = get_settings()
        from strategy_forge.llm.client import _resolve_backend

        resolved = _resolve_backend()
        return {
            "status": "ok",
            "app": current.app_name,
            "version": __version__,
            "env": current.app_env,
            "llm_backend_resolved": resolved,
            "llm_backend_env": current.llm_backend,
            "llm_mock_env": current.llm_mock,
            "anthropic_api_key_set": bool(current.anthropic_api_key),
            "claude_bridge_url": current.claude_bridge_url,
            "database": "sqlite" if "sqlite" in current.database_url else "external",
            "event_bus": current.event_bus,
            "storage_backend": current.storage_backend,
        }

    @app.get("/")
    async def root() -> dict[str, str]:
        return {"message": f"{settings.app_name} API", "docs": "/docs"}

    app.include_router(hello_router)
    app.include_router(sessions_router)
    app.include_router(events_router)
    app.include_router(reports_router)

    logger.info(
        "app.started",
        version=__version__,
        env=settings.app_env,
        llm_mock=settings.llm_mock,
    )
    return app


app = create_app()
