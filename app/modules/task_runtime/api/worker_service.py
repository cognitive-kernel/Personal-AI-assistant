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
_runtimes: list[TaskRuntime] = []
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


def _worker_factory(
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


def start_worker_lanes(lanes: list[dict[str, Any]]) -> None:
    """Start isolated worker lanes; only HTTP endpoint handlers cross module boundaries."""
    global _runtimes, _signature
    if not isinstance(lanes, list) or not lanes:
        raise ValueError("lanes must be a non-empty list.")
    normalized_lanes: list[dict[str, Any]] = []
    for lane in lanes:
        if not isinstance(lane, dict) or not set(lane).issubset({
            "handlers", "worker_count", "worker_prefix", "poll_interval",
            "lease_seconds", "restrict_task_types", "exclude_task_types",
        }):
            raise ValueError("Every worker lane must contain only supported configuration fields.")
        handlers = _normalize_handlers(lane.get("handlers"))
        worker_count = lane.get("worker_count", 1)
        if isinstance(worker_count, bool) or not isinstance(worker_count, int) or not 1 <= worker_count <= 8:
            raise ValueError("worker_count must be an integer from 1 to 8.")
        worker_prefix = lane.get("worker_prefix", "task-worker")
        if not isinstance(worker_prefix, str) or not worker_prefix.strip() or len(worker_prefix) > 100:
            raise ValueError("worker_prefix must contain 1–100 characters.")
        poll_interval = lane.get("poll_interval", 0.5)
        lease_seconds = lane.get("lease_seconds", 300)
        if isinstance(poll_interval, bool) or not isinstance(poll_interval, (int, float)) or poll_interval <= 0:
            raise ValueError("poll_interval must be positive.")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds < 1:
            raise ValueError("lease_seconds must be a positive integer.")
        restrict = lane.get("restrict_task_types", True)
        if not isinstance(restrict, bool):
            raise ValueError("restrict_task_types must be a boolean.")
        excluded = lane.get("exclude_task_types")
        if excluded is not None and (
            not isinstance(excluded, (list, tuple))
            or any(not isinstance(item, str) or not item.strip() for item in excluded)
        ):
            raise ValueError("exclude_task_types must be a list of non-empty task types.")
        normalized_lanes.append({
            "handlers": handlers,
            "worker_count": worker_count,
            "worker_prefix": worker_prefix.strip(),
            "poll_interval": float(poll_interval),
            "lease_seconds": lease_seconds,
            "restrict_task_types": restrict,
            "exclude_task_types": tuple(excluded) if excluded is not None else None,
        })
    signature = json.dumps(normalized_lanes, sort_keys=True, separators=(",", ":"))
    with _lock:
        if _runtimes and all(runtime.is_healthy for runtime in _runtimes):
            if _signature != signature:
                raise RuntimeError("Task Runtime workers are already running with different lane configuration.")
            return
        if _runtimes:
            stopped = True
            for runtime in reversed(_runtimes):
                stopped = runtime.stop(timeout=10.0) and stopped
            if not stopped:
                raise RuntimeError("Previous Task Runtime workers did not stop; refusing overlapping workers.")
            _runtimes = []
            _signature = None

        task_service.initialize_task_store()
        started: list[TaskRuntime] = []
        try:
            for lane in normalized_lanes:
                def lane_worker_factory(worker_id, handler_config, *, lease_seconds, restrict_task_types=None, exclude_task_types=None, _lane=lane):
                    return _worker_factory(
                        worker_id,
                        handler_config,
                        lease_seconds=lease_seconds,
                        restrict_task_types=_lane["restrict_task_types"],
                        exclude_task_types=_lane["exclude_task_types"],
                    )

                runtime = TaskRuntime(
                    lane["handlers"],
                    worker_factory=lane_worker_factory,
                    worker_count=lane["worker_count"],
                    worker_prefix=lane["worker_prefix"],
                    poll_interval=lane["poll_interval"],
                    lease_seconds=lane["lease_seconds"],
                    restrict_task_types=lane["restrict_task_types"],
                    exclude_task_types=lane["exclude_task_types"],
                )
                runtime.start()
                started.append(runtime)
        except Exception:
            for runtime in reversed(started):
                runtime.stop(timeout=10.0)
            raise
        _runtimes = started
        _signature = signature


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
    """Start a single module-owned worker lane."""
    start_worker_lanes([{
        "handlers": handlers,
        "worker_count": worker_count,
        "worker_prefix": worker_prefix,
        "poll_interval": poll_interval,
        "lease_seconds": lease_seconds,
        "restrict_task_types": restrict_task_types,
        "exclude_task_types": exclude_task_types,
    }])


def stop_workers(*, timeout: float = 10.0) -> bool:
    """Stop all module-owned workers and clear their configuration after shutdown."""
    global _runtimes, _signature
    with _lock:
        stopped = True
        for runtime in reversed(_runtimes):
            stopped = runtime.stop(timeout=timeout) and stopped
        if stopped:
            _runtimes = []
            _signature = None
        return stopped


def workers_running() -> bool:
    with _lock:
        return bool(_runtimes) and all(runtime.is_running for runtime in _runtimes)


def workers_healthy() -> bool:
    """Return true when each runtime's supervisor and required maintenance loop are alive.

    Individual worker threads are restarted by the in-process supervisor; a temporary
    worker restart must not cause the OS-process supervisor to restart the whole process.
    """
    with _lock:
        return bool(_runtimes) and all(
            runtime.is_running and runtime.is_supervisor_healthy for runtime in _runtimes
        )


def start_workers_from_environment() -> bool:
    """Start worker lanes from explicit Host-supplied endpoint configuration."""
    raw_lanes = os.environ.get("TASK_RUNTIME_TASK_LANES_JSON", "").strip()
    if raw_lanes:
        try:
            lanes = json.loads(raw_lanes)
        except json.JSONDecodeError as exc:
            raise ValueError("TASK_RUNTIME_TASK_LANES_JSON must contain valid JSON.") from exc
        start_worker_lanes(lanes)
        return True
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


__all__ = [
    "start_workers",
    "start_worker_lanes",
    "stop_workers",
    "workers_running",
    "start_workers_from_environment",
]
