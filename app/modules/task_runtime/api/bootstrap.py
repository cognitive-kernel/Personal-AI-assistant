"""Standalone Task Runtime API and application composition."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from ..application import manager as task_service
from ..domain.contracts import TaskManagerError, TaskNotFoundError
from .config import get_managed_task_types
from .routes import create_task_router
from .security import require_loopback_client


def create_router(*, on_cancel=None):
    """Create the Task Runtime router using only this module's own services."""
    return create_task_router(
        on_cancel=on_cancel,
        task_service=task_service,
        require_client=require_loopback_client,
        feature_managed_task_types=get_managed_task_types(),
        task_manager_error=TaskManagerError,
        task_not_found_error=TaskNotFoundError,
    )


def create_app(*, title: str = "Task Runtime") -> FastAPI:
    """Create a standalone FastAPI application with module-owned startup."""
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task_service.initialize_task_store()
        from .worker_service import start_workers_from_environment, stop_workers
        workers_started = start_workers_from_environment()
        try:
            yield
        finally:
            if workers_started:
                stop_workers(timeout=10.0)

    app = FastAPI(title=title, lifespan=lifespan)
    app.include_router(create_router())

    @app.get(
        "/api/tasks/health",
        include_in_schema=False,
        dependencies=[Depends(require_loopback_client)],
    )
    def health() -> dict[str, object]:
        """Expose a loopback-only readiness contract for the external process supervisor."""
        task_service.initialize_task_store()
        from .worker_service import workers_healthy
        return {
            "status": "ok",
            "contract_version": 1,
            "workers_healthy": workers_healthy(),
        }

    return app
