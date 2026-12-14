"""Standalone FastAPI application for the Cloud Resources module."""
from __future__ import annotations

import os

from fastapi import FastAPI

from .routes import create_router


def create_app() -> FastAPI:
    """Create the public HTTP API without importing the Host or peer modules."""
    app = FastAPI(title="Portable Cloud Resources", version="1")
    app.include_router(create_router())

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {
            "module": "cloud-resources",
            "status": "ok",
            "contract_version": 1,
        }

    return app


def main() -> None:
    """Run the standalone API on loopback only."""
    import uvicorn

    try:
        port = int(os.getenv("CLOUD_RESOURCES_PORT", "8015"))
    except ValueError as exc:
        raise SystemExit("CLOUD_RESOURCES_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("CLOUD_RESOURCES_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=port,
        log_level=os.getenv("CLOUD_RESOURCES_LOG_LEVEL", "info"),
    )
