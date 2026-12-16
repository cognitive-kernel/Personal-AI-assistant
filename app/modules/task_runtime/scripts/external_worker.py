"""Run the Task Runtime API and its workers without importing the Host."""
from __future__ import annotations

import ipaddress
import os


def _loopback_host(value: str) -> str:
    host = value.strip()
    try:
        loopback = ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = host.casefold() == "localhost"
    if not loopback:
        raise ValueError("TASK_RUNTIME_SERVICE_HOST must be a loopback address.")
    return host


def _port(value: str) -> int:
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("TASK_RUNTIME_SERVICE_PORT must be an integer from 1 to 65535.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("TASK_RUNTIME_SERVICE_PORT must be an integer from 1 to 65535.")
    return port


def main() -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit(
            "The Task Runtime HTTP extra is required. Install with: pip install '.[http]'"
        ) from exc

    from ..api import create_app, start_workers_from_environment, stop_workers

    host = _loopback_host(os.environ.get("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1"))
    port = _port(os.environ.get("TASK_RUNTIME_SERVICE_PORT", "8081"))
    if not start_workers_from_environment():
        raise RuntimeError(
            "Set TASK_RUNTIME_TASK_LANES_JSON or TASK_RUNTIME_TASK_HANDLERS_JSON "
            "to a non-empty versioned HTTP endpoint configuration."
        )

    try:
        uvicorn.run(
            create_app(),
            host=host,
            port=port,
            log_level=os.environ.get("TASK_RUNTIME_LOG_LEVEL", "info").lower(),
        )
    finally:
        if not stop_workers(timeout=15.0):
            raise RuntimeError("Task Runtime workers did not stop before the shutdown deadline.")


if __name__ == "__main__":
    main()
