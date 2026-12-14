"""Allow-listed task adapter for isolated Python sandbox execution.

The handler is disabled by default. Its Docker executable and image are
administrator-configured environment values; task payloads cannot override them.
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Callable, Protocol

from ..adapters import runner as sandbox
from ..infrastructure import task_runtime_client
from . import consent as sandbox_consent


class TaskContext(Protocol):
    task_id: int

    def checkpoint(self, value: dict[str, Any]) -> Any: ...
    def control_status(self) -> str: ...


class SandboxTaskInterrupted(RuntimeError):
    """The Task Runtime lease was lost or the task was paused/cancelled."""


class SandboxConsentRevoked(RuntimeError):
    """Sandbox consent was revoked while a workload was running."""


logger = logging.getLogger("personal_ai_assistant.sandbox_tasks")

SANDBOX_TASK_TYPE = "sandbox.run_python"
SANDBOX_LANGUAGE_TASK_TYPE = "sandbox.run_language"
_IMAGE_REF = re.compile(
    r"^(?:python|docker\.io/library/python):[A-Za-z0-9._-]+@sha256:[0-9a-f]{64}$"
)
_ALLOWED_PAYLOAD_KEYS = {"source_code", "input_data", "timeout_seconds", "max_output_bytes"}


def handler_from_environment(
    *,
    allow_language_runners: bool = False,
    expected_task_type: str | None = None,
) -> Callable[
    [dict[str, Any], dict[str, Any] | None, TaskContext], dict[str, Any]
] | None:
    """Return a handler only after explicit opt-in and valid local configuration."""
    enabled = os.getenv("SANDBOX_ENABLED", "").strip().lower()
    if enabled in {"", "0", "false", "no", "off"}:
        return None
    if enabled not in {"1", "true", "yes", "on"}:
        raise ValueError("SANDBOX_ENABLED must be a boolean value.")

    executable_value = os.getenv("SANDBOX_DOCKER_EXECUTABLE", "").strip()
    image = os.getenv("SANDBOX_PYTHON_IMAGE", "").strip()
    if not executable_value:
        raise ValueError("SANDBOX_DOCKER_EXECUTABLE is required when sandbox is enabled.")
    executable = Path(executable_value).expanduser()
    if not executable.is_absolute() or not executable.is_file():
        raise ValueError("SANDBOX_DOCKER_EXECUTABLE must be an existing absolute file path.")
    if not _IMAGE_REF.fullmatch(image):
        raise ValueError("SANDBOX_PYTHON_IMAGE must be an official Python image pinned by SHA-256 digest.")
    node_image = os.getenv("SANDBOX_NODE_IMAGE", "").strip()
    rust_image = os.getenv("SANDBOX_RUST_IMAGE", "").strip()
    if allow_language_runners:
        if node_image and not sandbox.is_valid_language_image_reference(node_image, "javascript"):
            raise ValueError("SANDBOX_NODE_IMAGE must be an official Node image pinned by SHA-256 digest.")
        if rust_image and not sandbox.is_valid_language_image_reference(rust_image, "rust"):
            raise ValueError("SANDBOX_RUST_IMAGE must be an official Rust image pinned by SHA-256 digest.")

    def handle(
        payload: dict[str, Any],
        checkpoint: dict[str, Any] | None,
        context: TaskContext,
    ) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError("Sandbox task payload must be a JSON object.")
        allowed_keys = _ALLOWED_PAYLOAD_KEYS | ({"language"} if allow_language_runners else set())
        if set(payload) - allowed_keys:
            raise ValueError("Sandbox task payload contains unsupported fields.")
        language = payload.get("language", "python")
        if not isinstance(language, str) or language not in ({"python", "sqlite", "javascript", "rust"} if allow_language_runners else {"python"}):
            raise ValueError("Unsupported sandbox language.")
        input_data = payload.get("input_data", "")
        if (
            not isinstance(input_data, str)
            or "\x00" in input_data
            or len(input_data.encode("utf-8")) > 8192
        ):
            raise ValueError("input_data must be NUL-free text of at most 8 KiB.")
        if language != "python" and input_data:
            raise ValueError("input_data is supported only for Python sandbox execution.")
        selected_image = image
        if language == "javascript":
            selected_image = node_image
            if not selected_image:
                raise ValueError("SANDBOX_NODE_IMAGE is required for JavaScript factual tests.")
        elif language == "rust":
            selected_image = rust_image
            if not selected_image:
                raise ValueError("SANDBOX_RUST_IMAGE is required for Rust factual tests.")
        source_code = payload.get("source_code")
        if not isinstance(source_code, str) or not source_code.strip():
            raise ValueError("source_code must be non-empty text.")
        if len(source_code.encode("utf-8")) > 64 * 1024 or "\x00" in source_code:
            raise ValueError("source_code exceeds the allowed size or contains NUL characters.")

        timeout_seconds = payload.get("timeout_seconds", 10)
        max_output_bytes = payload.get("max_output_bytes", 32 * 1024)
        if (
            isinstance(timeout_seconds, bool)
            or not isinstance(timeout_seconds, int)
            or not 1 <= timeout_seconds <= 120
        ):
            raise ValueError("timeout_seconds must be an integer from 1 to 120.")
        if (
            isinstance(max_output_bytes, bool)
            or not isinstance(max_output_bytes, int)
            or not 1 <= max_output_bytes <= 65536
        ):
            raise ValueError("max_output_bytes must be an integer from 1 to 65536.")

        if not sandbox_consent.is_enabled():
            raise ValueError("Sandbox execution requires explicit, current user consent.")

        source_hash = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
        context.checkpoint(
            {
                "phase": "sandbox_started",
                "source_sha256": source_hash,
                "image": selected_image,
                "language": language,
            }
        )
        last_consent_check = 0.0
        consent_revoked = False

        def control_check() -> str:
            nonlocal last_consent_check, consent_revoked
            status = context.control_status()
            if status != "running":
                return status
            now = time.monotonic()
            if now - last_consent_check >= 0.5:
                last_consent_check = now
                if not sandbox_consent.is_enabled():
                    consent_revoked = True
                    return "control_unavailable"
            return "running"

        if language in {"javascript", "rust"}:
            result = sandbox.run_language(
                source_code,
                language=language,
                docker_executable=executable,
                image=selected_image,
                timeout_seconds=timeout_seconds,
                max_output_bytes=max_output_bytes,
                control_check=control_check,
                task_id=context.task_id,
            )
        else:
            result = sandbox.run_python(
                source_code,
                docker_executable=executable,
                image=selected_image,
                timeout_seconds=timeout_seconds,
                max_output_bytes=max_output_bytes,
                control_check=control_check,
                task_id=context.task_id,
                stdin_text=input_data or None,
            )
        evidence = {
            "phase": "sandbox_finished",
            "source_sha256": source_hash,
            "image": selected_image,
            "language": language,
            "execution_status": result.status,
            "exit_code": result.exit_code,
            "duration_ms": result.duration_ms,
        }
        context.checkpoint(evidence)
        if consent_revoked:
            raise SandboxConsentRevoked("Sandbox execution stopped because user consent was revoked.")
        control_status = context.control_status()
        if control_status in {"paused", "cancelled", "lease_lost"}:
            raise SandboxTaskInterrupted("Sandbox task was interrupted by Task Runtime control.")
        if control_status != "running":
            raise task_runtime_client.TaskRuntimeUnavailable("Task Runtime control state is unavailable.")
        return {
            **evidence,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "reason": result.reason,
        }

    return handle



class _RemoteTaskContext:
    def __init__(self, *, task_id: int, worker_id: str, lease_epoch: int) -> None:
        self.task_id = task_id
        self.worker_id = worker_id
        self.lease_epoch = lease_epoch

    def checkpoint(self, value: dict[str, Any]) -> dict[str, Any]:
        saved = task_runtime_client.save_checkpoint(
            self.task_id,
            self.worker_id,
            self.lease_epoch,
            value,
        )
        if saved.get("status") in {"paused", "cancelled"}:
            raise SandboxTaskInterrupted(f"Sandbox task {saved['status']} at checkpoint.")
        return saved

    def control_status(self) -> str:
        try:
            task = task_runtime_client.get_task(self.task_id)
        except task_runtime_client.TaskRuntimeUnavailable:
            return "control_unavailable"
        if task is None:
            return "control_unavailable"
        if task.get("worker_id") != self.worker_id or task.get("lease_epoch") != self.lease_epoch:
            return "lease_lost"
        return str(task.get("status", "control_unavailable"))


def assert_task_owner(*, task_id: int, worker_id: str, lease_epoch: int) -> dict[str, Any]:
    task = task_runtime_client.get_task(task_id)
    if (
        task is None
        or task.get("status") != "running"
        or task.get("worker_id") != worker_id
        or task.get("lease_epoch") != lease_epoch
    ):
        raise SandboxTaskInterrupted("Sandbox task no longer owns the active Task Runtime lease.")
    return task


def handle_sandbox_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    allow_language_runners: bool = False,
) -> dict[str, Any]:
    """Run Sandbox execution with a module-owned remote Task Runtime context."""
    assert_task_owner(task_id=task_id, worker_id=worker_id, lease_epoch=lease_epoch)
    handler = handler_from_environment(allow_language_runners=allow_language_runners)
    if handler is None:
        raise ValueError("Sandbox execution is disabled or not configured.")
    context = _RemoteTaskContext(
        task_id=task_id,
        worker_id=worker_id,
        lease_epoch=lease_epoch,
    )
    return handler(payload, checkpoint, context)


def cleanup_terminal_containers() -> None:
    """Clean stale containers using terminal IDs from the module-owned Task Runtime client."""
    enabled = os.getenv("SANDBOX_ENABLED", "").strip().lower()
    if enabled not in {"1", "true", "yes", "on"}:
        return
    executable_value = os.getenv("SANDBOX_DOCKER_EXECUTABLE", "").strip()
    executable = Path(executable_value).expanduser()
    if not executable_value or not executable.is_absolute() or not executable.is_file():
        logger.warning("Sandbox cleanup skipped: configured Docker executable is unavailable.")
        return

    # TaskWorker.run_once() calls claim_next_task() before runtime maintenance, so
    # expired leases are reconciled by the queue before terminal IDs are collected.
    terminal_ids = set(task_runtime_client.list_terminal_task_ids(limit=1000, min_terminal_age_seconds=60))
    result = sandbox.cleanup_orphaned_containers(
        docker_executable=executable,
        terminal_task_ids=terminal_ids,
        min_age_seconds=60,
    )
    if result.removed:
        logger.info("Removed %d stale sandbox container(s).", len(result.removed))
    if result.errors:
        logger.warning("Sandbox cleanup reported %d error(s): %s", len(result.errors), "; ".join(result.errors))
