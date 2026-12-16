"""Standalone loopback FastAPI application for the Sandbox module."""
from __future__ import annotations

import ipaddress
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from ..application.lifecycle import start_maintenance, stop_maintenance
from .routes import create_router


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_application: FastAPI):
        start_maintenance()
        try:
            yield
        finally:
            if not stop_maintenance(timeout=5.0):
                import logging
                logging.getLogger(__name__).warning(
                    "Sandbox maintenance did not stop before the API shutdown deadline."
                )

    application = FastAPI(
        title="Portable Sandbox Runner",
        version="1",
        lifespan=lifespan,
    )
    application.include_router(create_router())

    @application.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "sandbox", "status": "ok", "contract_version": 1}

    return application


def main() -> None:
    """Run the standalone service, refusing non-loopback network exposure."""
    import uvicorn

    host = os.getenv("SANDBOX_API_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise SystemExit("SANDBOX_API_HOST must be an IP address.") from exc
    if not address.is_loopback:
        raise SystemExit("Sandbox standalone API may bind only to a loopback address.")

    try:
        port = int(os.getenv("SANDBOX_API_PORT", "8015"))
    except ValueError as exc:
        raise SystemExit("SANDBOX_API_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("SANDBOX_API_PORT must be between 1 and 65535.")

    uvicorn.run(
        create_app(),
        host=host,
        port=port,
        log_level=os.getenv("SANDBOX_API_LOG_LEVEL", "info"),
    )
