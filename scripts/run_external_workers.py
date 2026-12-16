"""Run Task Runtime workers in a dedicated process, separate from the Host API."""
from __future__ import annotations

import ipaddress
import os

import uvicorn

from app.host.module_registry import discover_task_handlers
from app.modules.task_runtime.api import create_app, start_worker_lanes, stop_workers


def _worker_count(name: str, default: int = 1) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer from 1 to 8.") from exc
    if not 1 <= value <= 8:
        raise ValueError(f"{name} must be an integer from 1 to 8.")
    return value


def build_worker_lanes() -> list[dict]:
    """Compose manifest-declared HTTP handlers without importing module implementations."""
    research = discover_task_handlers(module_names={"research"})
    learning = discover_task_handlers(module_names={"learning"})
    system = discover_task_handlers(module_names={"cloud_resources"})
    engineering = discover_task_handlers(module_names={"autonomous_engineering"})
    application = discover_task_handlers(
        module_names={"programming", "sandbox", "knowledge", "experience"}
    )

    lanes: list[dict] = []
    for handlers, prefix, count in (
        (research, "chat-worker", _worker_count("CHAT_MAX_CONCURRENT_JOBS")),
        (learning, "learning-worker", _worker_count("LEARNING_MAX_CONCURRENT_JOBS")),
        (system, "system-worker", 1),
        (engineering, "autonomous-engineering-worker", 1),
        (application, "application-worker", _worker_count("PROGRAMMING_MAX_CONCURRENT_JOBS")),
    ):
        if handlers:
            lanes.append({
                "handlers": handlers,
                "worker_count": count,
                "worker_prefix": prefix,
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
    if not lanes:
        raise RuntimeError("No manifest-declared Task Runtime HTTP handlers were discovered.")
    return lanes


def main() -> None:
    host = os.environ.get("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1").strip()
    try:
        is_loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loopback = host.casefold() == "localhost"
    if not is_loopback:
        raise ValueError("TASK_RUNTIME_SERVICE_HOST must be a loopback address.")
    raw_port = os.environ.get("TASK_RUNTIME_SERVICE_PORT", "8081").strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("TASK_RUNTIME_SERVICE_PORT must be between 1 and 65535.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("TASK_RUNTIME_SERVICE_PORT must be between 1 and 65535.")

    # This process must use the same TASK_RUNTIME_DB_PATH and lock path as Host.
    # The worker service owns only worker execution; queue persistence remains in Task Runtime.
    start_worker_lanes(build_worker_lanes())
    try:
        uvicorn.run(create_app(), host=host, port=port, log_level="info")
    finally:
        if not stop_workers(timeout=15.0):
            raise RuntimeError("Task Runtime workers did not stop before the shutdown deadline.")


if __name__ == "__main__":
    main()
