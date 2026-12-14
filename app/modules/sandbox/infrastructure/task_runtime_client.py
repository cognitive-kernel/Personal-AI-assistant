"""Sandbox-owned HTTP client for the versioned Task Runtime managed-task contract."""
from __future__ import annotations

import ipaddress
import json
import os
from http.client import HTTPException as HTTPClientException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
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
    raw = os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or port == 0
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


def is_enabled() -> bool:
    value = os.environ.get("SANDBOX_TASK_RUNTIME_ENABLED", "true").strip().lower()
    return value in {"1", "true", "yes", "on"}


def _headers() -> dict[str, str]:
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    return {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }


def get_task(task_id: int) -> dict[str, Any] | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    if not is_enabled():
        raise TaskRuntimeUnavailable("Task Runtime is disabled.")
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime endpoint is not configured.")
    request = Request(
        f"{base}/api/tasks/v1/{quote(str(task_id), safe='')}",
        headers=_headers(),
        method="GET",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime task response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
        task = envelope.get("task") if isinstance(envelope, dict) else None
        if (
            not isinstance(envelope, dict)
            or envelope.get("contract_version") != 1
            or not isinstance(task, dict)
            or task.get("id") != task_id
        ):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid task envelope.")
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
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    if not isinstance(worker_id, str) or not worker_id.strip() or len(worker_id) > 200:
        raise ValueError("worker_id must contain 1–200 characters.")
    if isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1:
        raise ValueError("lease_epoch must be a positive integer.")
    if not isinstance(checkpoint, dict):
        raise ValueError("checkpoint must be an object.")
    if not is_enabled():
        raise TaskRuntimeUnavailable("Task Runtime is disabled.")
    base = _origin()
    if base is None:
        raise TaskRuntimeUnavailable("Task Runtime endpoint is not configured.")
    body = {
        "contract_version": 1,
        "worker_id": worker_id.strip(),
        "lease_epoch": lease_epoch,
        "checkpoint": checkpoint,
    }
    request = Request(
        f"{base}/api/tasks/v1/{quote(str(task_id), safe='')}/checkpoint",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers=_headers(),
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime checkpoint response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
        task = envelope.get("task") if isinstance(envelope, dict) else None
        if (
            not isinstance(envelope, dict)
            or envelope.get("contract_version") != 1
            or not isinstance(task, dict)
            or task.get("id") != task_id
        ):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint envelope.")
        return task
    except (HTTPError, URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime checkpoint request failed.") from exc


def create_managed_task(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    priority: int = 0,
) -> dict[str, Any] | None:
    """Create a Sandbox task through Task Runtime HTTP contract v1.

    Returns None when Task Runtime is disabled, unconfigured or unavailable.
    """
    if not isinstance(task_type, str) or not 1 <= len(task_type.strip()) <= 120:
        raise ValueError("task_type must contain 1–120 characters.")
    if not isinstance(payload, dict):
        raise ValueError("Sandbox task payload must be an object.")
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key.strip()) <= 200:
        raise ValueError("dedupe_key must contain 1–200 characters.")
    if isinstance(priority, bool) or not isinstance(priority, int) or not -100000 <= priority <= 100000:
        raise ValueError("priority is outside the supported range.")
    if not is_enabled():
        return None
    base = _origin()
    if base is None:
        return None

    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    body = {
        "contract_version": 1,
        "task_type": task_type.strip(),
        "payload": payload,
        "dedupe_key": dedupe_key.strip(),
        "priority": priority,
        "max_attempts": 1,
    }
    request = Request(
        f"{base}/api/tasks/v1/managed",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(result, dict)
            or isinstance(result.get("id"), bool)
            or not isinstance(result.get("id"), int)
            or result["id"] < 1
            or result.get("task_type") != task_type.strip()
            or not isinstance(result.get("payload"), dict)
            or not isinstance(result.get("status"), str)
        ):
            return None
        return result
    except (HTTPError, URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError):
        return None


def list_terminal_task_ids(
    *,
    limit: int = 1000,
    min_terminal_age_seconds: int = 60,
) -> list[int]:
    """List settled Task Runtime IDs over its versioned HTTP API; unavailable means no cleanup."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000.")
    if (
        isinstance(min_terminal_age_seconds, bool)
        or not isinstance(min_terminal_age_seconds, int)
        or not 0 <= min_terminal_age_seconds <= 86400
    ):
        raise ValueError("min_terminal_age_seconds must be between 0 and 86400.")
    if not is_enabled():
        return []
    base = _origin()
    if base is None:
        return []
    from urllib.parse import urlencode

    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    query = urlencode({
        "limit": limit,
        "min_terminal_age_seconds": min_terminal_age_seconds,
    })
    request = Request(
        f"{base}/api/tasks/v1/terminal-ids?{query}",
        headers={
            "Accept": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="GET",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return []
        envelope = json.loads(raw.decode("utf-8"))
        if not isinstance(envelope, dict):
            return []
        task_ids = envelope.get("task_ids")
        if envelope.get("contract_version") != 1 or not isinstance(task_ids, list) or len(task_ids) > limit:
            return []
        if any(isinstance(value, bool) or not isinstance(value, int) or value < 1 for value in task_ids):
            return []
        return sorted(set(task_ids))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return []
