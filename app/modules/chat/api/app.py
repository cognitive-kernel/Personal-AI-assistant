"""Standalone FastAPI application for the portable Chat module."""
from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from chat import configure as configure_chat
from chat.adapters.learning import configure_learning_client
from .routes import router

_INDEX_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "index.html"


def _configure_optional_learning() -> None:
    enabled = os.getenv("CHAT_LEARNING_API_ENABLED", "").strip().casefold() in {
        "1", "true", "yes", "on",
    }
    try:
        timeout = float(os.getenv("CHAT_LEARNING_API_TIMEOUT_SECONDS", "2"))
    except ValueError:
        timeout = 2.0
    try:
        configure_learning_client(
            base_url=os.getenv("CHAT_LEARNING_API_BASE_URL"),
            timeout_seconds=timeout,
            token=os.getenv("LEARNING_API_TOKEN"),
            enabled=enabled,
        )
    except (TypeError, ValueError):
        # A malformed optional endpoint must disable Learning, not prevent Chat startup.
        configure_learning_client(enabled=False)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    # A standalone process always uses Chat-owned storage, never an injected Host DB.
    configure_chat()
    _configure_optional_learning()
    yield


def create_app() -> FastAPI:
    """Create a Host-free Chat HTTP application with module-owned UI and storage."""
    app = FastAPI(
        title="Portable Chat Module",
        version="1",
        lifespan=_lifespan,
    )
    app.include_router(router)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index() -> HTMLResponse:
        return HTMLResponse(_INDEX_TEMPLATE.read_text(encoding="utf-8"))

    @app.get("/healthz")
    def health() -> dict[str, object]:
        return {"module": "chat", "status": "ok", "contract_version": 1}

    return app


def main() -> None:
    """Run the standalone Chat service; remote binding requires explicit opt-in."""
    import uvicorn

    host = os.getenv("CHAT_BIND_HOST", "127.0.0.1").strip()
    if host not in {"127.0.0.1", "localhost", "::1"} and os.getenv("CHAT_ALLOW_REMOTE_BIND") != "1":
        raise SystemExit("Remote Chat binding requires CHAT_ALLOW_REMOTE_BIND=1.")
    try:
        port = int(os.getenv("CHAT_PORT", "8001"))
    except ValueError as exc:
        raise SystemExit("CHAT_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("CHAT_PORT must be between 1 and 65535.")
    uvicorn.run(
        create_app(),
        host=host,
        port=port,
        log_level=os.getenv("CHAT_LOG_LEVEL", "info"),
    )
