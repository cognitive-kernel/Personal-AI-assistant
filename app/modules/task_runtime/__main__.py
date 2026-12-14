"""Run the standalone Task Runtime HTTP service."""
from __future__ import annotations

import os


def main() -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise SystemExit(
            "The Task Runtime HTTP extra is required. Install with: pip install '.[http]'"
        ) from exc

    from .api import create_app

    host = os.environ.get("TASK_RUNTIME_API_HOST", "127.0.0.1").strip() or "127.0.0.1"
    raw_port = os.environ.get("TASK_RUNTIME_API_PORT", "8081").strip()
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise SystemExit("TASK_RUNTIME_API_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise SystemExit("TASK_RUNTIME_API_PORT must be between 1 and 65535.")

    uvicorn.run(
        create_app(),
        host=host,
        port=port,
        log_level=os.environ.get("TASK_RUNTIME_LOG_LEVEL", "info").lower(),
    )


if __name__ == "__main__":
    main()
