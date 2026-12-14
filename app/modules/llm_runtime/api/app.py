"""Standalone loopback FastAPI application for LLM Runtime."""
from __future__ import annotations

import ipaddress
import os

from fastapi import FastAPI

from .routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="Portable LLM Runtime", version="1")
    app.include_router(router)

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "llm_runtime", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the service on loopback unless remote access is explicitly secured."""
    import uvicorn

    host = os.getenv("LLM_RUNTIME_BIND_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise SystemExit("LLM_RUNTIME_BIND_HOST must be an IP address.") from exc
    if not address.is_loopback:
        token = os.getenv("LLM_RUNTIME_API_TOKEN", "").strip()
        if os.getenv("LLM_RUNTIME_ALLOW_REMOTE", "").strip() != "1" or len(token) < 32:
            raise SystemExit("Remote binding requires LLM_RUNTIME_ALLOW_REMOTE=1 and a 32-character LLM_RUNTIME_API_TOKEN.")
    try:
        port = int(os.getenv("LLM_RUNTIME_API_PORT", "8014"))
    except ValueError as exc:
        raise SystemExit("LLM_RUNTIME_API_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("LLM_RUNTIME_API_PORT must be between 1 and 65535.")
    uvicorn.run(create_app(), host=host, port=port, log_level=os.getenv("LLM_RUNTIME_API_LOG_LEVEL", "info"))
