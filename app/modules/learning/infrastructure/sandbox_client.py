"""Learning-owned HTTP client for the optional Sandbox execution API."""
from __future__ import annotations

import ipaddress
import json
import os
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import task_runtime_client

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 65536
_ALLOWED_EXECUTION_STATES = {
    "succeeded", "failed", "timed_out", "paused", "cancelled",
    "output_limit_exceeded", "unavailable",
}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("SANDBOX_API_BASE_URL", "").strip())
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
        return f"{parsed.scheme}://{parsed.netloc}" if loopback else None
    except ValueError:
        return None


def _headers() -> dict[str, str]:
    token = os.environ.get("SANDBOX_API_TOKEN", "").strip()
    return {
        "Accept": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }


def _unavailable(reason: str) -> dict[str, Any]:
    return {
        "execution_status": "unavailable",
        "exit_code": None,
        "stdout": "",
        "stderr": "",
        "duration_ms": 0,
        "reason": reason[:300],
    }


def execution_status() -> dict[str, bool]:
    """Return fail-closed Sandbox readiness; unavailable/disabled Sandbox is non-fatal."""
    base = _origin()
    if base is None:
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    request = Request(f"{base}/api/sandbox/consent", headers=_headers(), method="GET")
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError("Sandbox status response exceeded the size limit.")
        envelope: Any = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    consent = envelope.get("consent") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict)
        or envelope.get("contract_version") != 1
        or not isinstance(consent, dict)
        or type(consent.get("enabled")) is not bool
        or type(envelope.get("runtime_configured")) is not bool
        or type(envelope.get("execution_enabled")) is not bool
        or envelope["execution_enabled"] is not (consent["enabled"] and envelope["runtime_configured"])
    ):
        return {"available": False, "consent_enabled": False, "runtime_configured": False, "execution_enabled": False}
    return {
        "available": True,
        "consent_enabled": consent["enabled"],
        "runtime_configured": envelope["runtime_configured"],
        "execution_enabled": envelope["execution_enabled"],
    }


def execute_test(
    source_code: str,
    *,
    request_id: str,
    context: Any,
    timeout_seconds: int = 10,
    max_output_bytes: int = 8192,
    input_data: str = "",
) -> dict[str, Any]:
    """Queue one sandbox test over HTTP and poll its public Task Runtime resource."""

    if not isinstance(source_code, str) or not source_code.strip() or len(source_code.encode("utf-8")) > 64 * 1024:
        raise ValueError("Sandbox source must contain 1–65536 UTF-8 bytes.")
    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 100:
        raise ValueError("request_id must contain 1–100 characters.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 120:
        raise ValueError("timeout_seconds must be between 1 and 120.")
    if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) or not 1 <= max_output_bytes <= 65536:
        raise ValueError("max_output_bytes must be between 1 and 65536.")
    if (
        not isinstance(input_data, str)
        or "\\x00" in input_data
        or len(input_data.encode("utf-8")) > 8192
    ):
        raise ValueError("input_data must be NUL-free text of at most 8 KiB.")
    if not callable(getattr(context, "checkpoint", None)) or not callable(getattr(context, "control_status", None)):
        raise ValueError("A task context with checkpoint and control_status is required.")

    if not task_runtime_client.is_configured():
        return _unavailable("Task Runtime HTTP endpoint is not configured.")
    readiness = execution_status()
    if readiness.get("execution_enabled") is not True:
        return _unavailable("Sandbox is unavailable, unconfigured, or lacks current explicit consent.")
    base = _origin()
    if base is None:
        return _unavailable("Sandbox API endpoint is not configured.")
    body = {
        "source_code": source_code,
        "timeout_seconds": timeout_seconds,
        "max_output_bytes": max_output_bytes,
        "request_id": request_id,
    }
    if input_data:
        body["input_data"] = input_data
    request = Request(
        f"{base}/api/sandbox/run",
        data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
        headers={**_headers(), "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return _unavailable("Sandbox queue response exceeded the size limit.")
        envelope = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return _unavailable("Sandbox HTTP request failed or was rejected.")
    task = envelope.get("task") if isinstance(envelope, dict) else None
    task_id = task.get("id") if isinstance(task, dict) else None
    if (
        not isinstance(envelope, dict) or envelope.get("contract_version") != 1
        or isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1
        or task.get("task_type") != "sandbox.run_python"
        or task.get("status") not in {"queued", "running", "paused"}
    ):
        return _unavailable("Sandbox returned an invalid execution task contract.")

    deadline = time.monotonic() + min(180.0, max(30.0, timeout_seconds + 60.0))
    unavailable_polls = 0
    while time.monotonic() < deadline:
        parent_status = context.control_status()
        if parent_status != "running":
            if parent_status in {"pause_requested", "paused"}:
                task_runtime_client.pause_task(task_id)
                return {
                    "execution_status": "paused", "exit_code": None, "stdout": "",
                    "stderr": "", "duration_ms": 0, "reason": "Parent review task was paused.",
                }
            task_runtime_client.cancel_task(task_id)
            return {
                "execution_status": "cancelled", "exit_code": None, "stdout": "",
                "stderr": "", "duration_ms": 0, "reason": "Parent review task was cancelled or lost control.",
            }
        context.checkpoint({"phase": "sandbox_child_waiting", "child_task_id": task_id, "request_id": request_id})
        child = task_runtime_client.get_task(task_id)
        if child is None:
            unavailable_polls += 1
            if unavailable_polls >= 3:
                task_runtime_client.cancel_task(task_id)
                return _unavailable("Task Runtime could not return the Sandbox task resource.")
        elif isinstance(child, dict):
            unavailable_polls = 0
            child_status = child.get("status")
            if child_status == "paused":
                task_runtime_client.resume_task(task_id)
            elif child_status in {"succeeded", "failed", "cancelled"}:
                result = child.get("result")
                if child_status == "succeeded" and isinstance(result, dict):
                    execution_state = result.get("execution_status")
                    if (
                        execution_state in _ALLOWED_EXECUTION_STATES
                        and isinstance(result.get("stdout"), str)
                        and isinstance(result.get("stderr"), str)
                        and (result.get("exit_code") is None or (
                            isinstance(result.get("exit_code"), int) and not isinstance(result.get("exit_code"), bool)
                        ))
                        and isinstance(result.get("duration_ms"), int)
                    ):
                        return {
                            "execution_status": execution_state,
                            "exit_code": result.get("exit_code"),
                            "stdout": result["stdout"],
                            "stderr": result["stderr"],
                            "duration_ms": result["duration_ms"],
                            "reason": result.get("reason"),
                        }
                return {
                    "execution_status": "cancelled" if child_status == "cancelled" else "failed",
                    "exit_code": None, "stdout": "", "stderr": "", "duration_ms": 0,
                    "reason": "Sandbox task did not return a valid execution result.",
                }
        time.sleep(0.25)
    task_runtime_client.cancel_task(task_id)
    return _unavailable("Sandbox execution did not finish before the bounded wait deadline.")
