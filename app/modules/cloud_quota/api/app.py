"""Standalone FastAPI application for the Cloud Quota module."""
from __future__ import annotations

import os

from fastapi import FastAPI

from .routes import create_router
from .security import require_loopback_client


def create_app() -> FastAPI:
    """Create a Host-free, loopback-only Cloud Quota API."""
    app = FastAPI(title="Portable Cloud Quota", version="1")
    app.include_router(create_router(require_client=require_loopback_client))

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "cloud_quota", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the read-only quota API on loopback only."""
    import uvicorn

    try:
        port = int(os.getenv("CLOUD_QUOTA_PORT", "8012"))
    except ValueError as exc:
        raise SystemExit("CLOUD_QUOTA_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("CLOUD_QUOTA_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host="127.0.0.1",
        port=port,
        log_level=os.getenv("CLOUD_QUOTA_LOG_LEVEL", "info"),
    )
