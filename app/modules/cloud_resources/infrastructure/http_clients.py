"""Cloud Resources-owned clients for versioned external module contracts.

No Host or sibling-module Python package is imported here. Task Runtime,
Research and Cloud Quota are accessed only through bounded HTTP requests.
"""
from __future__ import annotations

import ipaddress
import json
import os
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


_MAX_RESPONSE_BYTES = 1_000_000


class ExternalServiceUnavailable(RuntimeError):
    """An optional external service is disabled, unconfigured, or unreachable."""


class TaskManagerError(ExternalServiceUnavailable):
    """Task Runtime rejected an ownership or scheduling operation."""


class TaskInterrupted(RuntimeError):
    """Task Runtime durably settled a cooperative pause or cancellation."""


class CloudQuotaStoreError(ExternalServiceUnavailable):
    """Cloud Quota API is unavailable or rejected a versioned request."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(env_name: str, default: str, enabled_env: str) -> str:
    enabled = os.environ.get(enabled_env, "true").strip().casefold()
    if enabled in {"0", "false", "no", "off", "disabled"}:
        raise ExternalServiceUnavailable(f"{enabled_env} disables this optional dependency.")
    raw = os.environ.get(env_name, default).strip()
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
        raise ExternalServiceUnavailable(f"{env_name} must be a loopback HTTP or trusted HTTPS origin.") from exc


def _json_request(
    origin: str,
    path: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    token_env: str | None = None,
    timeout_seconds: float = 4.0,
) -> dict[str, Any]:
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Contract-Version": "1",
    }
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
    except HTTPError as exc:
        raise exc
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


class TaskRuntimeHTTPClient:
    """Task Runtime managed-task, task-state and checkpoint client."""

    TaskManagerError = TaskManagerError

    def _base(self) -> str:
        try:
            return _origin(
                "TASK_RUNTIME_API_BASE_URL",
                "http://127.0.0.1:8081",
                "CLOUD_RESOURCES_TASK_RUNTIME_ENABLED",
            )
        except ExternalServiceUnavailable as exc:
            raise TaskManagerError(str(exc)) from exc

    def _request(self, path: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            return _json_request(
                self._base(), path, method=method, payload=payload,
                token_env="TASK_RUNTIME_API_TOKEN", timeout_seconds=4.0,
            )
        except ExternalServiceUnavailable as exc:
            raise TaskManagerError("Task Runtime is unavailable.") from exc

    @staticmethod
    def _task(value: dict[str, Any], *, envelope: bool = False) -> dict[str, Any]:
        task = value.get("task") if envelope else value
        if (
            not isinstance(task, dict)
            or isinstance(task.get("id"), bool) or not isinstance(task.get("id"), int)
            or task["id"] < 1
            or not isinstance(task.get("task_type"), str)
            or not isinstance(task.get("status"), str)
        ):
            raise TaskManagerError("Task Runtime returned an invalid task envelope.")
        return task

    @staticmethod
    def _timestamp() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")

    def get_task(self, task_id: int) -> dict[str, Any] | None:
        if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
            raise ValueError("task_id must be a positive integer.")
        try:
            result = self._request(f"/api/tasks/v1/{quote(str(task_id), safe='')}")
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise TaskManagerError("Task Runtime task lookup failed.") from exc
        if result.get("contract_version") != 1:
            raise TaskManagerError("Task Runtime task lookup used an unsupported contract.")
        return self._task(result, envelope=True)

    def get_task_by_dedupe_key(self, dedupe_key: str) -> dict[str, Any] | None:
        if not isinstance(dedupe_key, str) or not dedupe_key.strip():
            raise ValueError("dedupe_key must be non-empty.")
        try:
            result = self._request(f"/api/tasks/v1/by-dedupe-key/{quote(dedupe_key.strip(), safe='')}")
        except HTTPError as exc:
            if exc.code == 404:
                return None
            raise TaskManagerError("Task Runtime deduplication lookup failed.") from exc
        return self._task(result)

    def create_task(
        self,
        task_type: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        max_attempts: int = 1,
        scheduled_at: datetime | None = None,
        dedupe_key: str | None = None,
        task_context: Any | None = None,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(task_type, str) or not task_type.strip() or not isinstance(payload, dict):
            raise ValueError("task_type and payload are invalid.")
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise ValueError("priority must be an integer.")
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or not 1 <= max_attempts <= 20:
            raise ValueError("max_attempts must be between 1 and 20.")
        if (expected_task_type is None) != (expected_payload is None):
            raise ValueError("expected task type and payload must be supplied together.")
        if task_context is not None and (expected_task_type is None or expected_payload is None):
            raise ValueError("parent task context requires an expected task type and payload.")
        parent = None
        if task_context is not None:
            parent = {
                "task_id": task_context.task_id,
                "worker_id": task_context.worker_id,
                "lease_epoch": task_context.lease_epoch,
            }
        request: dict[str, Any] = {
            "contract_version": 1,
            "task_type": task_type.strip(),
            "payload": payload,
            "dedupe_key": dedupe_key.strip() if isinstance(dedupe_key, str) and dedupe_key.strip() else uuid.uuid4().hex,
            "priority": priority,
            "max_attempts": max_attempts,
        }
        if scheduled_at is not None:
            if not isinstance(scheduled_at, datetime) or scheduled_at.tzinfo is None:
                raise ValueError("scheduled_at must be a timezone-aware datetime.")
            request["scheduled_at"] = scheduled_at.isoformat()
        if expected_task_type is not None:
            request["expected_task_type"] = expected_task_type
            request["expected_payload"] = expected_payload
            request["parent_context"] = parent
        try:
            result = self._request("/api/tasks/v1/managed", method="POST", payload=request)
        except HTTPError as exc:
            raise TaskManagerError(f"Task Runtime rejected task creation (HTTP {exc.code}).") from exc
        return self._task(result)

    def save_checkpoint(
        self, task_id: int, worker_id: str, checkpoint: dict[str, Any], *, lease_epoch: int
    ) -> dict[str, Any]:
        if not isinstance(checkpoint, dict):
            raise ValueError("checkpoint must be an object.")
        request = {
            "contract_version": 1,
            "worker_id": worker_id,
            "lease_epoch": lease_epoch,
            "checkpoint": checkpoint,
        }
        try:
            result = self._request(
                f"/api/tasks/v1/{quote(str(task_id), safe='')}/checkpoint", method="POST", payload=request
            )
        except HTTPError as exc:
            raise TaskManagerError(f"Task Runtime rejected checkpoint (HTTP {exc.code}).") from exc
        if result.get("contract_version") != 1:
            raise TaskManagerError("Task Runtime returned an unsupported checkpoint contract.")
        return self._task(result, envelope=True)


@dataclass(frozen=True)
class SourceDocument:
    url: str
    title: str
    text: str
    publication_date: str | None = None
    last_updated: str | None = None


class SourceDocumentList(list):
    def __init__(self, values=(), *, search_provider_diagnostics=None, fetch_diagnostics=None):
        super().__init__(values)
        self.search_provider_diagnostics = search_provider_diagnostics or []
        self.fetch_diagnostics = fetch_diagnostics or {}


class ResearchSourcesHTTPClient:
    """Research v1 source-discovery and safe-fetch client."""

    SourceDocument = SourceDocument

    def _base(self) -> str:
        return _origin(
            "CLOUD_RESOURCES_RESEARCH_API_BASE_URL",
            "http://127.0.0.1:8000",
            "CLOUD_RESOURCES_RESEARCH_ENABLED",
        )

    def _request(self, path: str, *, payload: dict[str, Any]) -> dict[str, Any]:
        return _json_request(
            self._base(), path, method="POST", payload=payload,
            token_env="RESEARCH_API_TOKEN", timeout_seconds=15.0,
        )

    @staticmethod
    def _document(value: Any) -> SourceDocument:
        if not isinstance(value, dict):
            raise ExternalServiceUnavailable("Research returned a malformed source document.")
        url, title, text = value.get("url"), value.get("title"), value.get("text")
        if (
            not isinstance(url, str) or not url.strip() or len(url) > 2048
            or not isinstance(title, str) or len(title) > 300
            or not isinstance(text, str) or len(text) > 100_000
        ):
            raise ExternalServiceUnavailable("Research returned a malformed source document.")
        publication_date = value.get("publication_date")
        last_updated = value.get("last_updated")
        if publication_date is not None and not isinstance(publication_date, str):
            raise ExternalServiceUnavailable("Research source publication date is invalid.")
        if last_updated is not None and not isinstance(last_updated, str):
            raise ExternalServiceUnavailable("Research source update date is invalid.")
        return SourceDocument(url, title, text, publication_date, last_updated)

    def discover_sources(self, query: str, *, limit: int = 3) -> SourceDocumentList:
        if not isinstance(query, str) or not query.strip() or len(query) > 1000:
            raise ValueError("Research query must contain 1–1000 characters.")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5:
            raise ValueError("Research result limit must be between 1 and 5.")
        try:
            result = self._request(
                "/api/research/v1/sources/discover",
                payload={"contract_version": 1, "query": query.strip(), "limit": limit},
            )
        except HTTPError as exc:
            raise ExternalServiceUnavailable(f"Research source discovery failed (HTTP {exc.code}).") from exc
        if result.get("contract_version") != 1 or not isinstance(result.get("sources"), list):
            raise ExternalServiceUnavailable("Research returned an unsupported source contract.")
        diagnostics = result.get("diagnostics")
        diagnostics = diagnostics if isinstance(diagnostics, dict) else {}
        sources = [self._document(item) for item in result["sources"]]
        if len(sources) > limit:
            raise ExternalServiceUnavailable("Research exceeded the requested source limit.")
        return SourceDocumentList(
            sources,
            search_provider_diagnostics=diagnostics.get("search_provider_diagnostics", []),
            fetch_diagnostics=diagnostics.get("fetch_diagnostics", {}),
        )

    def fetch_public_document(
        self, url: str, title_hint: str = "", *, max_chars: int = 4000
    ) -> SourceDocument:
        if not isinstance(url, str) or not url.strip():
            raise ValueError("source URL must be non-empty.")
        if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 500 <= max_chars <= 100_000:
            raise ValueError("max_chars must be between 500 and 100000.")
        try:
            result = self._request(
                "/api/research/v1/sources/fetch",
                payload={
                    "contract_version": 1,
                    "url": url.strip(),
                    "title_hint": title_hint[:200] if isinstance(title_hint, str) else "",
                    "max_chars": max_chars,
                },
            )
        except HTTPError as exc:
            raise ExternalServiceUnavailable(f"Research source fetch failed (HTTP {exc.code}).") from exc
        if result.get("contract_version") != 1 or "source" not in result:
            raise ExternalServiceUnavailable("Research returned an unsupported source contract.")
        return self._document(result["source"])

    @staticmethod
    def result_url_identity(url: str) -> str:
        from ..domain.candidate_extraction import normalize_source_url
        return normalize_source_url(url)[0]


class CloudQuotaHTTPClient:
    """Cloud Quota API client; consent and snapshots remain owned by Cloud Quota."""

    KAGGLE_PROVIDER_ID = "kaggle"
    KAGGLE_QUOTA_CONSENT_VERSION = "kaggle-quota-readonly-v1"
    OCI_PROVIDER_ID = "oracle_cloud"
    OCI_LIMIT_CONSENT_VERSION = "oci-readonly-limits-v1"
    CloudQuotaStoreError = CloudQuotaStoreError

    def _base(self) -> str:
        try:
            return _origin(
                "CLOUD_RESOURCES_CLOUD_QUOTA_API_BASE_URL",
                "http://127.0.0.1:8012",
                "CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED",
            )
        except ExternalServiceUnavailable as exc:
            raise CloudQuotaStoreError(str(exc)) from exc

    def _request(self, path: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            return _json_request(
                self._base(), path, method=method, payload=payload,
                token_env="CLOUD_QUOTA_API_TOKEN", timeout_seconds=15.0,
            )
        except HTTPError as exc:
            raise CloudQuotaStoreError(f"Cloud Quota request failed (HTTP {exc.code}).") from exc
        except ExternalServiceUnavailable as exc:
            raise CloudQuotaStoreError("Cloud Quota endpoint is disabled or unavailable.") from exc

    def get_provider_consent(self, provider_id: str = KAGGLE_PROVIDER_ID) -> dict[str, Any]:
        if provider_id != self.KAGGLE_PROVIDER_ID:
            raise ValueError("Unsupported Cloud Quota provider.")
        return self._request("/api/cloud-resources/kaggle-quota").get("consent") or {}

    def record_provider_consent(
        self, *, enabled: bool, user_consent: bool, executable_path: str = "",
        provider_id: str = KAGGLE_PROVIDER_ID,
    ) -> dict[str, Any]:
        if provider_id != self.KAGGLE_PROVIDER_ID:
            raise ValueError("Unsupported Cloud Quota provider.")
        result = self._request(
            "/api/cloud-resources/kaggle-quota/consent", method="PATCH",
            payload={"enabled": bool(enabled), "user_consent": bool(user_consent), "executable_path": executable_path},
        )
        return result.get("consent") or {}

    def list_provider_consent_events(self, provider_id: str = KAGGLE_PROVIDER_ID, *, limit: int = 20) -> list[dict[str, Any]]:
        if provider_id != self.KAGGLE_PROVIDER_ID:
            raise ValueError("Unsupported Cloud Quota provider.")
        return list(self._request("/api/cloud-resources/kaggle-quota").get("consent_events") or [])[:limit]

    def list_provider_quota_snapshots(self, provider_id: str = KAGGLE_PROVIDER_ID) -> list[dict[str, Any]]:
        if provider_id != self.KAGGLE_PROVIDER_ID:
            raise ValueError("Unsupported Cloud Quota provider.")
        return list(self._request("/api/cloud-resources/kaggle-quota").get("snapshots") or [])

    def save_provider_quota_snapshot(self, snapshot: Any = None, provider_id: str = KAGGLE_PROVIDER_ID, **_kwargs) -> list[dict[str, Any]]:
        if provider_id != self.KAGGLE_PROVIDER_ID:
            raise ValueError("Unsupported Cloud Quota provider.")
        # Snapshot production and persistence are performed by the owning module.
        return list(self._request("/api/cloud-resources/kaggle-quota/refresh", method="POST").get("snapshots") or [])

    def import_legacy_cloud_resources(self, _path: str) -> dict[str, int]:
        # Development quota databases are disposable; no cross-module database import is permitted.
        return {}

    def get_oci_limit_consent(self) -> dict[str, Any]:
        return self._request("/api/cloud-resources/oci-limits").get("consent") or {}

    def record_oci_limit_consent(
        self, *, enabled: bool, user_consent: bool, executable_path: str = "",
        config_file: str = "", profile: str = "", region: str = "", compartment_id: str = "",
    ) -> dict[str, Any]:
        result = self._request(
            "/api/cloud-resources/oci-limits/consent", method="PATCH",
            payload={
                "enabled": bool(enabled), "user_consent": bool(user_consent),
                "executable_path": executable_path, "config_file": config_file,
                "profile": profile, "region": region, "compartment_id": compartment_id,
            },
        )
        return result.get("consent") or {}

    def list_oci_limit_consent_events(self, *, limit: int = 20) -> list[dict[str, Any]]:
        return list(self._request("/api/cloud-resources/oci-limits").get("consent_events") or [])[:limit]

    def list_oci_limit_snapshots(self) -> list[dict[str, Any]]:
        return list(self._request("/api/cloud-resources/oci-limits").get("snapshots") or [])

    def save_oci_limit_snapshot(self, snapshot: Any = None, **_kwargs) -> list[dict[str, Any]]:
        return list(self._request("/api/cloud-resources/oci-limits/refresh", method="POST").get("snapshots") or [])


task_runtime = TaskRuntimeHTTPClient()
research_sources = ResearchSourcesHTTPClient()
cloud_quota = CloudQuotaHTTPClient()


class RemoteTaskContext:
    """Primitive-identity task context backed only by the external Task Runtime API."""

    def __init__(
        self, *, task_id: int, worker_id: str, lease_epoch: int,
        checkpoint_data: dict[str, Any] | None = None,
    ) -> None:
        self.task_id = task_id
        self.worker_id = worker_id
        self.lease_epoch = lease_epoch
        self.checkpoint_data = checkpoint_data

    def _owned_task(self, *, expected_task_type: str | None = None, expected_payload: dict[str, Any] | None = None) -> dict[str, Any]:
        task = task_runtime.get_task(self.task_id)
        if task is None:
            raise TaskManagerError("Task disappeared from Task Runtime.")
        if (
            task.get("worker_id", task.get("lease_owner")) != self.worker_id
            or task.get("lease_epoch") != self.lease_epoch
        ):
            raise TaskManagerError("Task lease ownership changed.")
        if expected_task_type is not None and (
            task.get("task_type") != expected_task_type or task.get("payload") != expected_payload
        ):
            raise TaskManagerError("Task ownership contract changed.")
        status = task.get("status")
        if status != "running":
            if status in {"pause_requested", "cancel_requested", "paused", "cancelled"}:
                raise TaskInterrupted(f"Task control state is {status}.")
            raise TaskManagerError("Task is not actively running.")
        return task

    def assert_current(
        self, _connection=None, *, expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> None:
        self._owned_task(expected_task_type=expected_task_type, expected_payload=expected_payload)

    @contextmanager
    def mutation_guard(self, *, expected_task_type: str, expected_payload: dict[str, Any]):
        self.assert_current(expected_task_type=expected_task_type, expected_payload=expected_payload)
        yield lambda: self.assert_current(expected_task_type=expected_task_type, expected_payload=expected_payload)
        self.assert_current(expected_task_type=expected_task_type, expected_payload=expected_payload)

    def checkpoint(self, value: dict[str, Any]) -> dict[str, Any]:
        result = task_runtime.save_checkpoint(
            self.task_id, self.worker_id, value, lease_epoch=self.lease_epoch
        )
        self.checkpoint_data = result.get("checkpoint")
        if result.get("status") == "paused":
            raise TaskInterrupted("Task paused at checkpoint.")
        if result.get("status") == "cancelled":
            raise TaskInterrupted("Task cancelled at checkpoint.")
        return result

    def control_status(self) -> str:
        task = task_runtime.get_task(self.task_id)
        if task is None:
            raise TaskManagerError("Task disappeared from Task Runtime.")
        if task.get("worker_id", task.get("lease_owner")) != self.worker_id or task.get("lease_epoch") != self.lease_epoch:
            raise TaskManagerError("Task lease ownership changed.")
        return str(task.get("status", "unknown"))


__all__ = [
    "ExternalServiceUnavailable", "TaskManagerError", "TaskInterrupted",
    "TaskRuntimeHTTPClient", "ResearchSourcesHTTPClient", "CloudQuotaHTTPClient",
    "SourceDocument", "SourceDocumentList", "RemoteTaskContext",
    "task_runtime", "research_sources", "cloud_quota",
]
