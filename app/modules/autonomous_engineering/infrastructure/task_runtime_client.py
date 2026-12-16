"""Autonomous Engineering's bounded HTTP client for the versioned Task Runtime API."""
from __future__ import annotations

import ipaddress
import json
import os
from http.client import HTTPException as HTTPClientException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 10.0
_CHECKPOINT_TIMEOUT_SECONDS = 5.0
_MAX_RESPONSE_BYTES = 1024 * 1024


class TaskRuntimeUnavailable(RuntimeError):
    """Task Runtime is disabled, unconfigured, or unreachable."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str:
    raw = os.environ.get("TASK_RUNTIME_API_BASE_URL", "").strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"} or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.casefold() == "localhost"
        if parsed.scheme == "http" and not loopback:
            raise ValueError
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError as exc:
        raise TaskRuntimeUnavailable("Task Runtime endpoint is not a valid trusted origin.") from exc


def _request(
    path: str,
    *,
    method: str,
    body: dict[str, Any] | None = None,
    timeout: float = _TIMEOUT_SECONDS,
) -> dict[str, Any]:
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    data = None if body is None else json.dumps(
        body, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")
    request = Request(f"{_origin()}{path}", data=data, headers=headers, method=method)
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(
            request, timeout=timeout
        ) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise TaskRuntimeUnavailable("Task Runtime response exceeded the size limit.")
        value = json.loads(raw.decode("utf-8"))
        if not isinstance(value, dict):
            raise TaskRuntimeUnavailable("Task Runtime returned an invalid response.")
        return value
    except HTTPError:
        raise
    except (URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise TaskRuntimeUnavailable("Task Runtime request failed.") from exc


def create_managed_task(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    parent_context: dict[str, Any] | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
    max_attempts: int = 3,
) -> dict[str, Any]:
    if not isinstance(task_type, str) or not 1 <= len(task_type.strip()) <= 100:
        raise ValueError("task_type must contain 1–100 characters.")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object.")
    if not isinstance(dedupe_key, str) or not 1 <= len(dedupe_key.strip()) <= 200:
        raise ValueError("dedupe_key must contain 1–200 characters.")
    if (parent_context is None) != (expected_task_type is None) or (parent_context is None) != (expected_payload is None):
        raise ValueError("Parent context and expected task contract must be supplied together.")
    if parent_context is not None and (
        set(parent_context) != {"task_id", "worker_id", "lease_epoch"}
        or type(parent_context.get("task_id")) is not int or parent_context["task_id"] < 1
        or not isinstance(parent_context.get("worker_id"), str) or not parent_context["worker_id"].strip()
        or type(parent_context.get("lease_epoch")) is not int or parent_context["lease_epoch"] < 1
        or not isinstance(expected_task_type, str) or not expected_task_type.strip()
        or not isinstance(expected_payload, dict)
    ):
        raise ValueError("Parent task context is invalid.")
    if type(max_attempts) is not int or not 1 <= max_attempts <= 20:
        raise ValueError("max_attempts must be between 1 and 20.")
    body = {
        "contract_version": 1,
        "task_type": task_type.strip(),
        "payload": payload,
        "dedupe_key": dedupe_key.strip(),
        "priority": 0,
        "max_attempts": max_attempts,
    }
    if parent_context is not None:
        body.update({
            "parent_context": parent_context,
            "expected_task_type": expected_task_type,
            "expected_payload": expected_payload,
        })
    try:
        value = _request(
            "/api/tasks/v1/managed",
            method="POST",
            body=body,
        )
    except HTTPError as exc:
        raise TaskRuntimeUnavailable(f"Task Runtime rejected cleanup task creation (HTTP {exc.code}).") from exc
    if value.get("task_type") != task_type.strip() or type(value.get("id")) is not int:
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid managed task.")
    return value


def get_task(task_id: int) -> dict[str, Any] | None:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    try:
        value = _request(f"/api/tasks/v1/{task_id}", method="GET")
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc
    task = value.get("task")
    if type(value.get("contract_version")) is not int or value["contract_version"] != 1 or not isinstance(task, dict) or type(task.get("id")) is not int or task["id"] != task_id:
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid task envelope.")
    return task


def save_checkpoint(
    task_id: int, worker_id: str, lease_epoch: int, checkpoint: dict[str, Any]
) -> dict[str, Any]:
    if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
        raise ValueError("task_id must be a positive integer.")
    if not isinstance(worker_id, str) or not 1 <= len(worker_id.strip()) <= 200:
        raise ValueError("worker_id must contain 1–200 characters.")
    if isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1:
        raise ValueError("lease_epoch must be a positive integer.")
    if not isinstance(checkpoint, dict):
        raise ValueError("checkpoint must be an object.")
    try:
        value = _request(
            "/api/tasks/v1/checkpoint",
            method="POST",
            body={
                "contract_version": 1,
                "task_id": task_id,
                "worker_id": worker_id.strip(),
                "lease_epoch": lease_epoch,
                "checkpoint": checkpoint,
            },
            timeout=_CHECKPOINT_TIMEOUT_SECONDS,
        )
    except HTTPError as exc:
        raise TaskRuntimeUnavailable(f"Task Runtime rejected cleanup checkpoint (HTTP {exc.code}).") from exc
    task = value.get("task")
    if type(value.get("contract_version")) is not int or value["contract_version"] != 1 or not isinstance(task, dict) or type(task.get("id")) is not int or task["id"] != task_id:
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid checkpoint envelope.")
    return task
