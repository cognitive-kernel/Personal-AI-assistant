"""Sandbox-owned HTTP client for the versioned Task Runtime managed-task contract."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024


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
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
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
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError):
        return None
