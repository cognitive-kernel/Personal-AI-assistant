"""Programming-owned HTTP client for the versioned Task Runtime contract."""
from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit
from typing import Any


class TaskRuntimeUnavailable(RuntimeError):
    """Task Runtime is disabled, unconfigured, or unreachable."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1_000_000


def _origin() -> str | None:
    enabled = os.getenv("PROGRAMMING_TASK_RUNTIME_ENABLED", "1").strip().casefold()
    if enabled in {"0", "false", "no", "off", "disabled"}:
        return None
    base = os.getenv("TASK_RUNTIME_API_BASE_URL", "").strip()
    if not base:
        return None
    parsed = urlsplit(base)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in {"", "/"}
    ):
        raise TaskRuntimeUnavailable("Task Runtime base URL must be an HTTP(S) origin.")
    try:
        loopback = ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        loopback = parsed.hostname.casefold() == "localhost"
    if not loopback:
        raise TaskRuntimeUnavailable("Task Runtime endpoints must use a loopback host.")
    return base.rstrip("/")


def _headers() -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Contract-Version": "1",
    }
    token = os.getenv("TASK_RUNTIME_API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _read_response(response) -> bytes:
    raw = response.read(_MAX_RESPONSE_BYTES + 1)
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise TaskRuntimeUnavailable("Task Runtime response exceeded the size limit.")
    return raw


def create_managed_task(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    priority: int = 0,
    max_attempts: int = 2,
) -> dict[str, Any]:
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime is disabled or not configured.")
    if not isinstance(task_type, str) or not task_type.strip():
        raise ValueError("task_type must be non-empty.")
    if not isinstance(payload, dict):
        raise ValueError("task payload must be an object.")
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key.strip()) <= 200:
        raise ValueError("dedupe_key must contain 1–200 characters.")
    if isinstance(priority, bool) or not isinstance(priority, int):
        raise ValueError("priority must be an integer.")
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 10:
        raise ValueError("max_attempts must be between 1 and 10.")
    body = {
        "contract_version": 1,
        "task_type": task_type.strip(),
        "payload": payload,
        "dedupe_key": dedupe_key.strip(),
        "priority": priority,
        "max_attempts": max_attempts,
    }
    request = urllib.request.Request(
        f"{base}/api/tasks/v1/managed",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            task = json.loads(_read_response(response).decode("utf-8"))
        if (
            not isinstance(task, dict)
            or isinstance(task.get("id"), bool)
            or not isinstance(task.get("id"), int)
            or task["id"] < 1
            or task.get("task_type") != task_type.strip()
            or not isinstance(task.get("status"), str)
        ):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task creation response.")
        return task
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime task creation failed.") from exc


def get_task(task_id: int) -> dict[str, Any] | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime is disabled or not configured.")
    request = urllib.request.Request(
        f"{base}/api/tasks/v1/{quote(str(task_id), safe='')}",
        headers=_headers(),
        method="GET",
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            envelope = json.loads(_read_response(response).decode("utf-8"))
        if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task envelope.")
        task = envelope.get("task")
        if not isinstance(task, dict) or task.get("id") != task_id:
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task record.")
        return task
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc


def save_checkpoint(
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    checkpoint: dict[str, Any],
) -> dict[str, Any]:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    if not isinstance(worker_id, str) or not worker_id.strip() or len(worker_id) > 200:
        raise ValueError("worker_id must contain 1–200 characters.")
    if isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1:
        raise ValueError("lease_epoch must be a positive integer.")
    if not isinstance(checkpoint, dict):
        raise ValueError("checkpoint must be an object.")
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime is disabled or not configured.")
    body = {
        "contract_version": 1,
        "worker_id": worker_id.strip(),
        "lease_epoch": lease_epoch,
        "checkpoint": checkpoint,
    }
    request = urllib.request.Request(
        f"{base}/api/tasks/v1/{quote(str(task_id), safe='')}/checkpoint",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            envelope = json.loads(_read_response(response).decode("utf-8"))
        task = envelope.get("task") if isinstance(envelope, dict) else None
        if envelope.get("contract_version") != 1 or not isinstance(task, dict) or task.get("id") != task_id:
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint response.")
        return task
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime checkpoint request failed.") from exc


__all__ = ["TaskRuntimeUnavailable", "create_managed_task", "get_task", "save_checkpoint"]
