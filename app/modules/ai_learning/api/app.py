"""Standalone FastAPI application for the AI Learning module."""
from __future__ import annotations

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI

from ..infrastructure.database import initialize_store
from ..application.lifecycle import start_maintenance, stop_maintenance
from . import routes, ui


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    """Initialize only the module-owned store; no Host database is opened."""
    initialize_store()
    try:
        start_maintenance()
        yield
    finally:
        stop_maintenance()


def create_app() -> FastAPI:
    """Create the Host-free AI Learning API and dashboard application."""
    app = FastAPI(title="Portable AI Learning", version="1", lifespan=_lifespan)
    app.include_router(routes.router)
    app.include_router(ui.router)

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "ai_learning", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the module on loopback; remote binding is intentionally unsupported."""
    import uvicorn

    try:
        port = int(os.getenv("AI_LEARNING_PORT", "8010"))
    except ValueError as exc:
        raise SystemExit("AI_LEARNING_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("AI_LEARNING_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=port,
        log_level=os.getenv("AI_LEARNING_LOG_LEVEL", "info"),
    )
