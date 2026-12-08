"""Module-owned lifecycle for workers using only versioned external task endpoints."""
from __future__ import annotations

import json
import os
import threading
from typing import Any

from ..application import manager as task_service
from ..application.runtime import TaskRuntime
from ..application.worker import HTTPTaskEndpoint, TaskWorker

_lock = threading.RLock()
_runtime: TaskRuntime | None = None
_signature: str | None = None


def _normalize_handlers(handlers: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(handlers, dict) or not handlers:
        raise ValueError("handlers must be a non-empty task-type mapping.")
    normalized: dict[str, dict[str, Any]] = {}
    for task_type, value in handlers.items():
        if not isinstance(task_type, str) or not task_type.strip() or len(task_type) > 100:
            raise ValueError("handler task types must contain 1–100 characters.")
        if not isinstance(value, dict) or not set(value).issubset({"url", "token_env", "timeout_seconds"}):
            raise ValueError("Every handler must be a versioned external HTTP endpoint configuration.")
        endpoint = HTTPTaskEndpoint(**value)
        normalized[task_type.strip()] = {
            "url": endpoint.url,
            "token_env": endpoint.token_env,
            "timeout_seconds": float(endpoint.timeout_seconds),
        }
    if len(normalized) != len(handlers):
        raise ValueError("handler task types must be unique after normalization.")
    return dict(sorted(normalized.items()))


def start_workers(
    handlers: dict[str, dict[str, Any]],
    *,
    worker_count: int = 1,
    worker_prefix: str = "task-worker",
    poll_interval: float = 0.5,
    lease_seconds: int = 300,
    restrict_task_types: bool = True,
    exclude_task_types: tuple[str, ...] | None = None,
) -> None:
    """Start Task Runtime workers; callable handlers and Host callbacks are forbidden."""
    global _runtime, _signature
    normalized = _normalize_handlers(handlers)
    signature = json.dumps(
        {
            "handlers": normalized,
            "worker_count": worker_count,
            "worker_prefix": worker_prefix,
            "poll_interval": poll_interval,
            "lease_seconds": lease_seconds,
            "restrict_task_types": restrict_task_types,
            "exclude_task_types": exclude_task_types,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    with _lock:
        if _runtime is not None and _runtime.is_healthy:
            if _signature != signature:
                raise RuntimeError("Task Runtime workers are already running with different configuration.")
            return
        if _runtime is not None and _runtime.is_running:
            if not _runtime.stop(timeout=10.0):
                raise RuntimeError("Previous Task Runtime workers did not stop; refusing overlapping workers.")
        task_service.initialize_task_store()

        def worker_factory(
            worker_id: str,
            handler_config: dict[str, dict[str, Any]],
            *,
            lease_seconds: int,
            exclude_task_types: tuple[str, ...] | None = None,
            restrict_task_types: bool = False,
        ) -> TaskWorker:
            return TaskWorker(
                worker_id,
                handler_config,
                lease_seconds=lease_seconds,
                restrict_task_types=restrict_task_types,
                exclude_task_types=exclude_task_types,
                queue_api=task_service,
            )

        runtime = TaskRuntime(
            normalized,
            worker_factory=worker_factory,
            worker_count=worker_count,
            worker_prefix=worker_prefix,
            poll_interval=poll_interval,
            lease_seconds=lease_seconds,
            restrict_task_types=restrict_task_types,
            exclude_task_types=exclude_task_types,
        )
        runtime.start()
        _runtime = runtime
        _signature = signature


def stop_workers(*, timeout: float = 10.0) -> bool:
    """Stop module-owned workers and clear their configuration after shutdown."""
    global _runtime, _signature
    with _lock:
        if _runtime is None:
            return True
        stopped = _runtime.stop(timeout=timeout)
        if stopped:
            _runtime = None
            _signature = None
        return stopped


def workers_running() -> bool:
    with _lock:
        return bool(_runtime is not None and _runtime.is_running)


def start_workers_from_environment() -> bool:
    """Start workers from Host-supplied JSON configuration, if explicitly present."""
    raw = os.environ.get("TASK_RUNTIME_TASK_HANDLERS_JSON", "").strip()
    if not raw:
        return False
    try:
        handlers = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("TASK_RUNTIME_TASK_HANDLERS_JSON must contain valid JSON.") from exc
    start_workers(
        handlers,
        worker_count=int(os.environ.get("TASK_RUNTIME_WORKER_COUNT", "1")),
        worker_prefix=os.environ.get("TASK_RUNTIME_WORKER_PREFIX", "task-worker"),
        poll_interval=float(os.environ.get("TASK_RUNTIME_POLL_INTERVAL", "0.5")),
        lease_seconds=int(os.environ.get("TASK_RUNTIME_LEASE_SECONDS", "300")),
    )
    return True


__all__ = ["start_workers", "stop_workers", "workers_running", "start_workers_from_environment"]
