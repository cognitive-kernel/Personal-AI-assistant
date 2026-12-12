"""Learning-owned loopback HTTP client for Task Runtime task-to-job lookup."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 1024 * 1024
_PAGE_SIZE = 100
_MAX_PAGES = 20
class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip())
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"} or not hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname.casefold() == "localhost"
        if not loopback:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def list_tasks(*, limit: int = 2000) -> list[dict[str, Any]]:
    """Return bounded task records; unavailable Task Runtime degrades to no usage metrics."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 2000:
        return []
    base = _origin()
    if base is None:
        return []
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    tasks: list[dict[str, Any]] = []
    cursor: str | None = None
    try:
        for _page in range(_MAX_PAGES):
            params = {"limit": str(_PAGE_SIZE)}
            if cursor:
                params["cursor"] = cursor
            request = Request(
                f"{base}/api/tasks?{urlencode(params)}",
                headers={
                    "Accept": "application/json",
                    "X-Contract-Version": "1",
                    **({"Authorization": f"Bearer {token}"} if token else {}),
                },
                method="GET",
            )
            with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
                raw = response.read(_MAX_BYTES + 1)
            if len(raw) > _MAX_BYTES:
                return []
            envelope = json.loads(raw.decode("utf-8"))
            if (
                not isinstance(envelope, dict)
                or set(envelope) != {"tasks", "next_cursor", "has_more"}
                or not isinstance(envelope["tasks"], list)
                or len(envelope["tasks"]) > _PAGE_SIZE
                or not isinstance(envelope["has_more"], bool)
                or (envelope["next_cursor"] is not None and not isinstance(envelope["next_cursor"], str))
            ):
                return []
            for item in envelope["tasks"]:
                if (
                    not isinstance(item, dict)
                    or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int)
                    or item["id"] < 1
                    or not isinstance(item.get("task_type"), str)
                    or not isinstance(item.get("payload"), dict)
                ):
                    return []
                tasks.append(dict(item))
                if len(tasks) >= limit:
                    return tasks
            next_cursor = envelope["next_cursor"]
            if not envelope["has_more"]:
                return tasks
            if not isinstance(next_cursor, str) or not next_cursor or next_cursor == cursor:
                return []
            cursor = next_cursor
        return tasks if not cursor else []
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return []


def create_managed_task(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    priority: int = 0,
    max_attempts: int = 3,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Create a durable task through Task Runtime HTTP contract version 1.

    If Task Runtime is missing, disabled or unavailable, return None. The
    Learning job remains persisted and can be reconciled by maintenance.
    """
    if not isinstance(task_type, str) or not task_type.strip() or len(task_type) > 100:
        raise ValueError("task_type must contain 1–100 characters.")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object.")
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key.strip()) <= 200:
        raise ValueError("dedupe_key must contain 1–200 characters.")
    if isinstance(priority, bool) or not isinstance(priority, int) or not -100000 <= priority <= 100000:
        raise ValueError("priority is outside the supported range.")
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
        raise ValueError("max_attempts must be between 1 and 20.")
    if (expected_task_type is None) != (expected_payload is None):
        raise ValueError("expected_task_type and expected_payload must be supplied together.")
    if (task_context is None) != (expected_task_type is None):
        raise ValueError("Parent task context and expected task contract must be supplied together.")

    parent_context = None
    if task_context is not None:
        task_id = getattr(task_context, "task_id", None)
        worker_id = getattr(task_context, "worker_id", None)
        lease_epoch = getattr(task_context, "lease_epoch", None)
        if (
            isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1
            or not isinstance(worker_id, str) or not worker_id.strip()
            or isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1
        ):
            raise ValueError("task_context does not contain a valid task lease identity.")
        if expected_task_type is None or expected_payload is None:
            raise ValueError("A parent task requires its expected task contract.")
        parent_context = {
            "task_id": task_id,
            "worker_id": worker_id,
            "lease_epoch": lease_epoch,
        }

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
        "max_attempts": max_attempts,
        "expected_task_type": expected_task_type,
        "expected_payload": expected_payload,
        "parent_context": parent_context,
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
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(result, dict)
            or isinstance(result.get("id"), bool) or not isinstance(result.get("id"), int)
            or result["id"] < 1
            or result.get("task_type") != task_type.strip()
            or not isinstance(result.get("payload"), dict)
            or not isinstance(result.get("status"), str)
        ):
            return None
        return result
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return None




def _get_task(url: str) -> dict[str, Any] | None:
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    request = Request(
        f"{base}{url}",
        headers={
            "Accept": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="GET",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(result, dict)
            or isinstance(result.get("id"), bool) or not isinstance(result.get("id"), int)
            or result["id"] < 1
            or not isinstance(result.get("status"), str)
        ):
            return None
        return result
    except HTTPError as exc:
        if exc.code == 404:
            return None
        return None
    except (URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def get_task_by_dedupe_key(dedupe_key: str) -> dict[str, Any] | None:
    """Read one Task Runtime record through the versioned dedupe-key endpoint."""
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key.strip()) <= 200:
        return None
    return _get_task(f"/api/tasks/v1/by-dedupe-key/{quote(dedupe_key.strip(), safe='')}")


def get_task(task_id: int) -> dict[str, Any] | None:
    """Read one Task Runtime record through its public task resource endpoint."""
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        return None
    return _get_task(f"/api/tasks/{quote(str(task_id), safe='')}")


def is_configured() -> bool:
    """Whether a Task Runtime HTTP endpoint or explicit transport is configured."""
    return _origin() is not None


def _task_action(task_id: int, action: str) -> dict[str, Any] | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        return None
    if action not in {"pause", "resume", "cancel"}:
        raise ValueError("Unsupported Task Runtime action.")
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    request = Request(
        f"{base}/api/tasks/{task_id}/{action}",
        headers={
            "Accept": "application/json",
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
        result = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(result, dict)
            or isinstance(result.get("id"), bool) or result.get("id") != task_id
            or not isinstance(result.get("status"), str)
        ):
            return None
        return result
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return None


def cancel_task(task_id: int) -> dict[str, Any] | None:
    """Cancel a child task through Task Runtime's public HTTP API."""
    return _task_action(task_id, "cancel")


def pause_task(task_id: int) -> dict[str, Any] | None:
    """Pause a child task through Task Runtime's public HTTP API."""
    return _task_action(task_id, "pause")


def resume_task(task_id: int) -> dict[str, Any] | None:
    """Resume a child task through Task Runtime's public HTTP API."""
    return _task_action(task_id, "resume")


def cancel_learning_task(job_id: int) -> dict[str, Any] | None:
    """Cancel the active Task Runtime record for a Learning job, if available."""
    if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
        raise ValueError("job_id must be a positive integer.")
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    headers = {
        "Accept": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    keys = (f"learning-job:{job_id}", f"learning-job:{job_id}:recovery:1")
    candidates: list[dict[str, Any] | None] = []
    try:
        for key in keys:
            request = Request(
                f"{base}/api/tasks/v1/by-dedupe-key/{quote(key, safe='')}",
                headers=headers,
                method="GET",
            )
            try:
                with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
                    raw = response.read(_MAX_BYTES + 1)
            except HTTPError as exc:
                if exc.code == 404:
                    candidates.append(None)
                    continue
                return None
            if len(raw) > _MAX_BYTES:
                return None
            item = json.loads(raw.decode("utf-8"))
            if (
                not isinstance(item, dict)
                or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int)
                or item["id"] < 1
                or not isinstance(item.get("status"), str)
            ):
                return None
            candidates.append(item)
        active = [
            item for item in candidates
            if item is not None and item["status"] not in {"completed", "failed", "cancelled"}
        ]
        if not active:
            return candidates[0] or candidates[1]
        task_id = int(active[-1]["id"])
        request = Request(
            f"{base}/api/tasks/v1/{task_id}/cancel",
            headers=headers,
            method="POST",
        )
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        return result if isinstance(result, dict) else None
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return None



def request_cancel(task_id: int) -> dict[str, Any] | None:
    """Request cancellation of one Task Runtime task through its public API."""
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    request = Request(
        f"{base}/api/tasks/v1/{task_id}/cancel",
        headers={
            "Accept": "application/json",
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
        result = json.loads(raw.decode("utf-8"))
        return result if isinstance(result, dict) else None
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return None



class TaskRuntimeUnavailable(RuntimeError):
    """Task Runtime could not validate the lease or persist a checkpoint."""


def save_checkpoint(
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    checkpoint: dict[str, Any],
) -> dict[str, Any]:
    """Persist a lease-fenced checkpoint through Task Runtime HTTP contract v1."""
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
        "worker_id": worker_id.strip(),
        "lease_epoch": lease_epoch,
        "checkpoint": checkpoint,
    }
    request = Request(
        f"{base}/api/tasks/v1/{task_id}/checkpoint",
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
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint contract.")
    return task
