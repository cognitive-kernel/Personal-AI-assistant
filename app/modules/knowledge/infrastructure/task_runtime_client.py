"""Knowledge-owned loopback HTTP client for Task Runtime lease operations."""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, Request, build_opener

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 1024 * 1024


class TaskRuntimeUnavailable(RuntimeError):
    """Task Runtime lease or checkpoint transport is unavailable."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip())
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        normalized_host = hostname.casefold()
        if normalized_host not in {"127.0.0.1", "localhost", "::1"}:
            return None
        authority = {
            "127.0.0.1": "127.0.0.1",
            "localhost": "localhost",
            "::1": "[::1]",
        }[normalized_host]
        port_suffix = f":{port}" if port is not None else ""
        return f"{parsed.scheme}://{authority}{port_suffix}"
    except ValueError:
        return None


def get_task(task_id: int) -> dict | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        return None
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    request = Request(
        f"{base}/api/tasks/v1/get",
        data=json.dumps(
            {"contract_version": 1, "task_id": task_id},
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8"),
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
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        envelope = json.loads(raw.decode("utf-8"))
        task = envelope.get("task") if isinstance(envelope, dict) else None
        if (
            not isinstance(envelope, dict)
            or envelope.get("contract_version") != 1
            or not isinstance(task, dict)
            or isinstance(task.get("id"), bool)
            or not isinstance(task.get("id"), int)
            or task["id"] != task_id
            or not isinstance(task.get("status"), str)
        ):
            return None
        return task
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def save_checkpoint(task_id: int, worker_id: str, lease_epoch: int, checkpoint: dict) -> dict:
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
        raise TaskRuntimeUnavailable("Task Runtime endpoint is disabled or unavailable.")
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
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
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime checkpoint response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        raise TaskRuntimeUnavailable(f"Task Runtime rejected the checkpoint (HTTP {exc.code}).") from exc
    except (URLError, TimeoutError, OSError, UnicodeError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime checkpoint API is unavailable.") from exc
    task = envelope.get("task") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict)
        or envelope.get("contract_version") != 1
        or not isinstance(task, dict)
        or task.get("id") != task_id
        or task.get("lease_epoch") != lease_epoch
        or task.get("worker_id", task.get("lease_owner")) != worker_id.strip()
        or not isinstance(task.get("status"), str)
    ):
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint response.")
    return task
