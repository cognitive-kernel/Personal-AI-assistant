"""Experience-owned clients for optional versioned module and model APIs.

This file deliberately imports no Host or sibling-module implementation. All
cross-module communication is bounded HTTP using JSON contract version 1.
"""
from __future__ import annotations

import ipaddress
import json
import os
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


_MAX_RESPONSE_BYTES = 1_000_000


class ExternalServiceUnavailable(RuntimeError):
    """An optional external dependency is disabled or unreachable."""


class TaskRuntimeUnavailable(ExternalServiceUnavailable):
    """Task Runtime could not validate the current lease or persist a checkpoint."""


class TaskInterrupted(RuntimeError):
    """The Task Runtime lease was paused or cancelled."""


class ResearchUnavailable(ExternalServiceUnavailable):
    """Research source acquisition is disabled or unavailable."""


class LLMUnavailable(ExternalServiceUnavailable):
    """The configured LLM Runtime is disabled or unavailable."""

    retryable = True


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(*, base_url_env: str, default: str, enabled_env: str) -> str:
    enabled = os.environ.get(enabled_env, "true").strip().casefold()
    if enabled in {"0", "false", "no", "off", "disabled"}:
        raise ExternalServiceUnavailable(f"Optional dependency {enabled_env} is disabled.")
    raw = os.environ.get(base_url_env, default).strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"} or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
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
        raise ExternalServiceUnavailable(f"{base_url_env} must be a loopback HTTP or trusted HTTPS origin.") from exc


def _request_json(
    origin: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    token_env: str | None = None,
    timeout_seconds: float,
) -> dict[str, Any]:
    headers = {"Accept": "application/json", "X-Contract-Version": "1"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token_env:
        token = os.environ.get(token_env, "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    request = Request(origin.rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=timeout_seconds) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
    except HTTPError:
        raise
    except (URLError, TimeoutError, OSError) as exc:
        raise ExternalServiceUnavailable("External module endpoint could not be reached.") from exc
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise ExternalServiceUnavailable("External module response exceeded the size limit.")
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise ExternalServiceUnavailable("External module returned invalid JSON.") from exc
    if not isinstance(value, dict):
        raise ExternalServiceUnavailable("External module returned a non-object response.")
    return value


def _validate_task(value: Any) -> dict[str, Any]:
    if (
        not isinstance(value, dict)
        or isinstance(value.get("id"), bool) or not isinstance(value.get("id"), int)
        or value["id"] < 1
        or not isinstance(value.get("task_type"), str)
        or not isinstance(value.get("status"), str)
    ):
        raise TaskRuntimeUnavailable("Task Runtime returned an invalid task record.")
    return value


class TaskRuntimeHTTPClient:
    """Experience-owned HTTP client for the Task Runtime managed-task contract."""

    def _base(self) -> str:
        try:
            return _origin(
                base_url_env="TASK_RUNTIME_API_BASE_URL",
                default="http://127.0.0.1:8081",
                enabled_env="EXPERIENCE_TASK_RUNTIME_ENABLED",
            )
        except ExternalServiceUnavailable as exc:
            raise TaskRuntimeUnavailable(str(exc)) from exc

    def _request(
        self,
        path: str,
        *,
        method: str = "GET",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        try:
            return _request_json(
                self._base(), path, method=method, payload=payload,
                token_env="TASK_RUNTIME_API_TOKEN", timeout_seconds=4.0,
            )
        except HTTPError as exc:
            if exc.code in {404, 409}:
                raise TaskRuntimeUnavailable(f"Task Runtime rejected the request (HTTP {exc.code}).") from exc
            raise TaskRuntimeUnavailable("Task Runtime request failed.") from exc
        except ExternalServiceUnavailable as exc:
            raise TaskRuntimeUnavailable("Task Runtime is unavailable.") from exc

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
            raise ValueError("task_id must be a positive integer.")
        try:
            envelope = _request_json(
                self._base(), f"/api/tasks/v1/{quote(str(task_id), safe='')}",
                token_env="TASK_RUNTIME_API_TOKEN", timeout_seconds=4.0,
            )
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise TaskRuntimeUnavailable("Task Runtime task lookup failed.") from exc
        except ExternalServiceUnavailable as exc:
            raise TaskRuntimeUnavailable("Task Runtime is unavailable.") from exc
        if envelope.get("contract_version") != 1:
            raise TaskRuntimeUnavailable("Task Runtime task contract version is unsupported.")
        return _validate_task(envelope.get("task"))

    def get_task_by_dedupe_key(self, dedupe_key: str) -> dict[str, Any] | None:
        if not isinstance(dedupe_key, str) or not dedupe_key.strip() or len(dedupe_key) > 200:
            raise ValueError("dedupe_key must contain 1–200 characters.")
        try:
            value = _request_json(
                self._base(),
                f"/api/tasks/v1/by-dedupe-key/{quote(dedupe_key.strip(), safe='')}",
                token_env="TASK_RUNTIME_API_TOKEN", timeout_seconds=4.0,
            )
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise TaskRuntimeUnavailable("Task Runtime deduplication lookup failed.") from exc
        except ExternalServiceUnavailable as exc:
            raise TaskRuntimeUnavailable("Task Runtime is unavailable.") from exc
        return _validate_task(value)

    def create_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        max_attempts: int = 1,
        dedupe_key: str | None = None,
    ) -> dict[str, Any]:
        if not isinstance(task_type, str) or not task_type.strip() or len(task_type) > 100:
            raise ValueError("task_type must contain 1–100 characters.")
        if not isinstance(payload, dict):
            raise ValueError("task payload must be an object.")
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise ValueError("priority must be an integer.")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
            raise ValueError("max_attempts must be between 1 and 20.")
        import uuid
        key = dedupe_key.strip() if isinstance(dedupe_key, str) and dedupe_key.strip() else uuid.uuid4().hex
        if len(key) > 200:
            raise ValueError("dedupe_key must contain at most 200 characters.")
        value = self._request(
            "/api/tasks/v1/managed",
            method="POST",
            payload={
                "contract_version": 1,
                "task_type": task_type.strip(),
                "payload": payload,
                "priority": priority,
                "max_attempts": max_attempts,
                "dedupe_key": key,
            },
        )
        return _validate_task(value)

    def save_checkpoint(
        self,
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
        envelope = self._request(
            f"/api/tasks/v1/{quote(str(task_id), safe='')}/checkpoint",
            method="POST",
            payload={
                "contract_version": 1,
                "worker_id": worker_id.strip(),
                "lease_epoch": lease_epoch,
                "checkpoint": checkpoint,
            },
        )
        if envelope.get("contract_version") != 1:
            raise TaskRuntimeUnavailable("Task Runtime checkpoint contract version is unsupported.")
        return _validate_task(envelope.get("task"))


class RemoteTaskContext:
    """Lease-fenced TaskContext implemented only through the Task Runtime HTTP API."""

    def __init__(
        self,
        *,
        task_id: int,
        worker_id: str,
        lease_epoch: int,
        checkpoint_data: dict[str, Any] | None = None,
    ) -> None:
        if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
            raise ValueError("task_id must be a positive integer.")
        if not isinstance(worker_id, str) or not worker_id.strip() or len(worker_id) > 200:
            raise ValueError("worker_id must contain 1–200 characters.")
        if isinstance(lease_epoch, bool) or not isinstance(lease_epoch, int) or lease_epoch < 1:
            raise ValueError("lease_epoch must be a positive integer.")
        self.task_id = task_id
        self.worker_id = worker_id.strip()
        self.lease_epoch = lease_epoch
        self.checkpoint_data = checkpoint_data

    def _current(
        self,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        task = task_runtime.get_task(self.task_id)
        if task is None:
            raise TaskRuntimeUnavailable("Task disappeared from Task Runtime.")
        if (
            task.get("worker_id", task.get("lease_owner")) != self.worker_id
            or task.get("lease_epoch") != self.lease_epoch
        ):
            raise TaskRuntimeUnavailable("Task lease ownership changed.")
        if expected_task_type is not None and (
            task.get("task_type") != expected_task_type
            or task.get("payload") != expected_payload
        ):
            raise TaskRuntimeUnavailable("Task ownership contract changed.")
        state = task.get("status")
        if state != "running":
            if state in {"pause_requested", "cancel_requested", "paused", "cancelled"}:
                raise TaskInterrupted(f"Task control state is {state}.")
            raise TaskRuntimeUnavailable("Task is not actively running.")
        return task

    def assert_current(
        self,
        _connection: Any = None,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> None:
        self._current(
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )

    @contextmanager
    def mutation_guard(
        self,
        *,
        expected_task_type: str,
        expected_payload: dict[str, Any],
    ):
        self.assert_current(
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )
        yield lambda: self.assert_current(
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )
        self.assert_current(
            expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )

    def checkpoint(self, value: dict[str, Any]) -> dict[str, Any]:
        task = task_runtime.save_checkpoint(
            self.task_id, self.worker_id, self.lease_epoch, value
        )
        self.checkpoint_data = task.get("checkpoint")
        if task.get("status") == "paused":
            raise TaskInterrupted("Task paused at checkpoint.")
        if task.get("status") == "cancelled":
            raise TaskInterrupted("Task cancelled at checkpoint.")
        return task

    def control_status(self) -> str:
        task = task_runtime.get_task(self.task_id)
        if task is None:
            raise TaskRuntimeUnavailable("Task disappeared from Task Runtime.")
        if (
            task.get("worker_id", task.get("lease_owner")) != self.worker_id
            or task.get("lease_epoch") != self.lease_epoch
        ):
            raise TaskRuntimeUnavailable("Task lease ownership changed.")
        return str(task.get("status", "unknown"))


@dataclass(frozen=True)
class SourceDocument:
    url: str
    title: str
    text: str
    publication_date: str | None = None
    last_updated: str | None = None


class ResearchHTTPClient:
    """Research source fetch client for the research-sources/v1 API."""

    def fetch_public_document(
        self,
        url: str,
        title_hint: str = "",
        *,
        max_chars: int = 6000,
    ) -> SourceDocument:
        if not isinstance(url, str) or not url.strip() or len(url) > 2048:
            raise ValueError("source URL must contain 1–2048 characters.")
        if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 500 <= max_chars <= 100000:
            raise ValueError("max_chars must be between 500 and 100000.")
        try:
            origin = _origin(
                base_url_env="EXPERIENCE_RESEARCH_API_BASE_URL",
                default="http://127.0.0.1:8000",
                enabled_env="EXPERIENCE_RESEARCH_ENABLED",
            )
            result = _request_json(
                origin,
                "/api/research/v1/sources/fetch",
                method="POST",
                payload={
                    "contract_version": 1,
                    "url": url.strip(),
                    "title_hint": title_hint[:200] if isinstance(title_hint, str) else "",
                    "max_chars": max_chars,
                },
                token_env="RESEARCH_API_TOKEN",
                timeout_seconds=15.0,
            )
        except HTTPError as exc:
            raise ResearchUnavailable(f"Research source fetch failed (HTTP {exc.code}).") from exc
        except ExternalServiceUnavailable as exc:
            raise ResearchUnavailable("Research source API is unavailable.") from exc
        if result.get("contract_version") != 1:
            raise ResearchUnavailable("Research source contract version is unsupported.")
        source = result.get("source")
        if not isinstance(source, dict):
            raise ResearchUnavailable("Research returned an invalid source object.")
        source_url, title, text = source.get("url"), source.get("title"), source.get("text")
        if (
            not isinstance(source_url, str) or not source_url.strip() or len(source_url) > 2048
            or not isinstance(title, str) or len(title) > 300
            or not isinstance(text, str) or len(text) > max_chars
        ):
            raise ResearchUnavailable("Research returned a malformed source document.")
        publication_date, last_updated = source.get("publication_date"), source.get("last_updated")
        if publication_date is not None and not isinstance(publication_date, str):
            raise ResearchUnavailable("Research returned an invalid publication date.")
        if last_updated is not None and not isinstance(last_updated, str):
            raise ResearchUnavailable("Research returned an invalid update date.")
        return SourceDocument(source_url, title, text, publication_date, last_updated)


class LLMRuntimeHTTPClient:
    """LLM Runtime HTTP client for chat and embeddings."""

    OllamaError = LLMUnavailable

    def _base(self) -> str:
        return _origin(
            base_url_env="EXPERIENCE_LLM_API_BASE_URL",
            default="http://127.0.0.1:8014",
            enabled_env="EXPERIENCE_LLM_ENABLED",
        )

    def chat(
        self,
        message: str,
        history: list[dict[str, Any]] | None = None,
        system_prompt: str | None = None,
        *,
        purpose: str = "chat",
        model_override: str | None = None,
        num_predict: int | None = None,
        num_ctx_override: int | None = None,
    ) -> str:
        if not isinstance(message, str) or not message.strip() or len(message) > 12000:
            raise ValueError("LLM message must contain 1–12000 characters.")
        try:
            result = _request_json(
                self._base(),
                "/api/llm/v1/chat",
                method="POST",
                payload={
                    "message": message,
                    "history": history or [],
                    "system_prompt": system_prompt,
                    "purpose": purpose,
                    "model_override": model_override,
                    "num_predict": num_predict,
                    "num_ctx_override": num_ctx_override,
                },
                token_env="LLM_RUNTIME_API_TOKEN",
                timeout_seconds=120.0,
            )
        except HTTPError as exc:
            raise LLMUnavailable(f"LLM Runtime chat failed (HTTP {exc.code}).") from exc
        except ExternalServiceUnavailable as exc:
            raise LLMUnavailable("LLM Runtime chat API is unavailable.") from exc
        response = result.get("response")
        if not isinstance(response, str) or not response.strip() or len(response) > 16000:
            raise LLMUnavailable("LLM Runtime returned an invalid chat response.")
        return response

    def embed(self, texts: list[str], *, model: str) -> list[list[float]]:
        if not isinstance(texts, list) or not 1 <= len(texts) <= 32:
            raise ValueError("embedding request requires 1–32 texts.")
        if any(not isinstance(text, str) or not text.strip() or len(text) > 6000 for text in texts):
            raise ValueError("embedding text must contain 1–6000 characters.")
        if not isinstance(model, str) or not model.strip() or len(model) > 200:
            raise ValueError("embedding model must contain 1–200 characters.")
        try:
            result = _request_json(
                self._base(),
                "/api/llm/v1/embeddings",
                method="POST",
                payload={"texts": texts, "model": model.strip()},
                token_env="LLM_RUNTIME_API_TOKEN",
                timeout_seconds=45.0,
            )
        except HTTPError as exc:
            raise LLMUnavailable(f"LLM Runtime embeddings failed (HTTP {exc.code}).") from exc
        except ExternalServiceUnavailable as exc:
            raise LLMUnavailable("LLM Runtime embeddings API is unavailable.") from exc
        vectors = result.get("embeddings")
        if (
            not isinstance(vectors, list) or len(vectors) != len(texts)
            or any(
                not isinstance(vector, list) or not vector or len(vector) > 8192
                or any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in vector)
                for vector in vectors
            )
        ):
            raise LLMUnavailable("LLM Runtime returned malformed embedding vectors.")
        return [[float(value) for value in vector] for vector in vectors]


task_runtime = TaskRuntimeHTTPClient()
research = ResearchHTTPClient()
llm_runtime = LLMRuntimeHTTPClient()


__all__ = [
    "ExternalServiceUnavailable", "TaskRuntimeUnavailable", "TaskInterrupted",
    "ResearchUnavailable", "LLMUnavailable", "SourceDocument",
    "TaskRuntimeHTTPClient", "RemoteTaskContext", "ResearchHTTPClient",
    "LLMRuntimeHTTPClient", "task_runtime", "research", "llm_runtime",
]
