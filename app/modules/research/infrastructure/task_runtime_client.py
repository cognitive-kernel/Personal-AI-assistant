"""Research-owned client for the versioned Task Runtime HTTP API."""
from __future__ import annotations

import ipaddress
import json
import os
from http.client import HTTPException as HTTPClientException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024


class TaskRuntimeUnavailable(RuntimeError):
    """Task Runtime is disabled, unconfigured, or unreachable."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    if os.environ.get("RESEARCH_TASK_RUNTIME_ENABLED", "true").strip().lower() not in {"1", "true", "yes", "on"}:
        return None
    raw = os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            return None
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.casefold() == "localhost"
        if not loopback:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def _headers() -> dict[str, str]:
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }


def create_managed_task(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    priority: int = 0,
    max_attempts: int = 1,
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
    request = Request(
        f"{base}/api/tasks/v1/managed",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime response exceeded the size limit.")
        task = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(task, dict)
            or isinstance(task.get("id"), bool)
            or not isinstance(task.get("id"), int)
            or task["id"] < 1
            or task.get("task_type") != task_type.strip()
            or not isinstance(task.get("status"), str)
        ):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task envelope.")
        return task
    except (HTTPError, URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime task creation failed.") from exc


def get_task(task_id: int) -> dict[str, Any] | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime is disabled or not configured.")
    request = Request(
        f"{base}/api/tasks/v1/get",
        data=json.dumps(
            {"contract_version": 1, "task_id": task_id},
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
        if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task envelope.")
        task = envelope.get("task")
        if not isinstance(task, dict):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task record.")
        return task
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc
    except (URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc


def save_checkpoint(
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    checkpoint: dict[str, Any],
) -> dict[str, Any]:
    """Persist a worker checkpoint through Task Runtime's lease-validated HTTP contract."""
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
        "task_id": task_id,
        "worker_id": worker_id.strip(),
        "lease_epoch": lease_epoch,
        "checkpoint": checkpoint,
    }
    request = Request(
        f"{base}/api/tasks/v1/checkpoint",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
        if not isinstance(envelope, dict):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint envelope.")
        task = envelope.get("task")
        if envelope.get("contract_version") != 1 or not isinstance(task, dict) or task.get("id") != task_id:
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint envelope.")
        return task
    except (HTTPError, URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime checkpoint request failed.") from exc
