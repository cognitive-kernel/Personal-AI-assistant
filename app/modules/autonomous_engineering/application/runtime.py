"""Shared repository, process and host-runtime adapters for Engineering."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Callable

from fastapi import HTTPException


def resolve_repository(
    default_repository: str,
    *,
    environment_key: str = "AUTONOMOUS_ENGINEERING_REPOSITORY",
) -> str:
    """Resolve and validate the configured owner/repository identifier."""
    value = os.getenv(environment_key, default_repository).strip()
    if "/" not in value or any(part in value for part in (" ", "\\", "..")):
        return default_repository
    owner, name = value.split("/", 1)
    return value if owner and name and "/" not in name else default_repository


def execute_command(
    command: list[str],
    timeout: int = 8,
    *,
    raise_os_error: bool = False,
    input_text: str | None = None,
    run_process: Callable[..., Any] | None = None,
) -> Any | None:
    """Run a subprocess without a shell and normalize timeout/OS failures."""
    runner = run_process or subprocess.run
    try:
        return runner(
            command,
            input=input_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return None
    except OSError:
        if raise_os_error:
            raise
        return None


def is_windows() -> bool:
    """Expose the current OS boundary through a single runtime owner."""
    return os.name == "nt"


def is_codex_context_variant(model: str, *, pattern) -> bool:
    """Identify reserved generated Context variants using the shared contract."""
    return bool(pattern.search(model.strip()))


def agent_runtime_directory(module_file: str | Path) -> Path:
    """Resolve the installed application/worktree root from the facade module."""
    return Path(module_file).resolve().parents[1]


def authenticated_github(*, which, run_command) -> str:
    """Return an authenticated GitHub CLI path or fail closed with API-safe errors."""
    gh = which("gh")
    if not gh:
        raise HTTPException(status_code=503, detail="GitHub CLI نصب نشده است.")
    auth = run_command(
        [gh, "auth", "status", "--hostname", "github.com"],
        timeout=8,
    )
    if not auth or auth.returncode != 0:
        raise HTTPException(status_code=503, detail="GitHub CLI احراز هویت نشده است.")
    return gh
