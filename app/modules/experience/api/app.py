"""Standalone loopback FastAPI application for the Experience module."""
from __future__ import annotations

import os

from fastapi import FastAPI

from .routes import router, experience_v1_router


def create_app() -> FastAPI:
    """Create the Experience API without importing the Host or peer modules."""
    app = FastAPI(title="Portable Experience", version="1")
    app.include_router(router)
    app.include_router(experience_v1_router)

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "experience", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the standalone API on loopback only."""
    import uvicorn

    try:
        port = int(os.getenv("EXPERIENCE_PORT", "8016"))
    except ValueError as exc:
        raise SystemExit("EXPERIENCE_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("EXPERIENCE_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=port,
        log_level=os.getenv("EXPERIENCE_LOG_LEVEL", "info"),
    )
