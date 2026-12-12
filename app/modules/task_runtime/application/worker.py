"""Allow-listed task dispatcher; deliberately does not execute arbitrary payloads."""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager, nullcontext
import logging
import sqlite3
import threading
import uuid
import time
import ipaddress
import json
import os
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from typing import Any, Callable

from .. import manager as default_task_manager
from ..contracts import TaskManagerError

TaskHandler = Callable[[dict[str, Any], dict[str, Any] | None, "TaskContext"], dict[str, Any]]
logger = logging.getLogger("personal_ai_assistant.task_worker")


class RetryableTaskError(RuntimeError):
    """Explicit handler contract for a domain failure that may succeed on retry."""


class PermanentTaskError(ValueError):
    """Explicit handler contract for a domain failure that must not be retried.

    It remains a ValueError subclass for compatibility with callers that already
    treat invalid domain inputs as validation failures.
    """


def is_retryable_task_error(error: Exception) -> bool:
    """Honor explicit handler policy, then preserve the legacy exception fallback."""
    if isinstance(error, PermanentTaskError):
        return False
    if isinstance(error, RetryableTaskError):
        return True
    return not isinstance(
        error,
        (ValueError, TypeError, KeyError, AssertionError, NotImplementedError, sqlite3.IntegrityError),
    )


def _is_transient_sqlite_lock_error(error: sqlite3.OperationalError) -> bool:
    """Return True only for SQLite BUSY/LOCKED errors safe to retry."""
    error_code = getattr(error, "sqlite_errorcode", None)
    if isinstance(error_code, int) and not isinstance(error_code, bool):
        return (error_code & 0xFF) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)

    # Some adapters and test doubles do not expose sqlite_errorcode. In that
    # case, accept only SQLite's known lock/busy message prefixes; do not retry
    # unrelated operational failures such as disk I/O or missing schema.
    message = str(error).strip().casefold()
    return message.startswith((
        "database is locked",
        "database table is locked",
        "database schema is locked",
        "database is busy",
    ))


class TaskInterrupted(RuntimeError):
    """Raised when a cooperative pause or cancellation has been settled."""


@dataclass(frozen=True)
class HTTPTaskEndpoint:
    """Versioned external module task endpoint configuration."""

    url: str
    token_env: str | None = None
    timeout_seconds: float = 30.0

    def __post_init__(self) -> None:
        if not isinstance(self.url, str) or not self.url.strip() or len(self.url) > 2048:
            raise ValueError("HTTP task endpoint URL must contain 1–2048 characters.")
        parsed = urlsplit(self.url.strip())
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("HTTP task endpoint must be an absolute HTTP(S) URL without credentials, query or fragment.")
        if parsed.scheme == "http":
            try:
                loopback = ipaddress.ip_address(parsed.hostname).is_loopback
            except ValueError:
                loopback = parsed.hostname.casefold() == "localhost"
            if not loopback:
                raise ValueError("Non-loopback HTTP task endpoints must use HTTPS.")
        if self.token_env is not None and (
            not isinstance(self.token_env, str)
            or not self.token_env.strip()
            or len(self.token_env) > 128
        ):
            raise ValueError("token_env must be a non-empty environment variable name or None.")
        if (
            isinstance(self.timeout_seconds, bool)
            or not isinstance(self.timeout_seconds, (int, float))
            or not 0.1 <= self.timeout_seconds <= 300
        ):
            raise ValueError("timeout_seconds must be between 0.1 and 300 seconds.")


class _NoTaskRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _HTTPTaskHandler:
    def __init__(self, endpoint: HTTPTaskEndpoint, *, task_type: str) -> None:
        self.endpoint = endpoint
        self.task_type = task_type

    def __call__(
        self,
        payload: dict[str, Any],
        checkpoint: dict[str, Any] | None,
        context: "TaskContext",
    ) -> dict[str, Any]:
        body = {
            "contract_version": 1,
            "task_type": self.task_type,
            "task_id": context.task_id,
            "worker_id": context.worker_id,
            "lease_epoch": context.lease_epoch,
            "payload": payload,
            "checkpoint": checkpoint,
        }
        headers = {
            "Content-Type": "application/json",
            "X-Contract-Version": "1",
        }
        if self.endpoint.token_env:
            token = os.environ.get(self.endpoint.token_env, "").strip()
            if token:
                headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.endpoint.url,
            data=json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with build_opener(ProxyHandler({}), _NoTaskRedirect()).open(
                request, timeout=float(self.endpoint.timeout_seconds)
            ) as response:
                raw = response.read(1_000_001)
        except HTTPError as exc:
            try:
                error_body = json.loads(exc.read(16_384).decode("utf-8"))
            except (ValueError, UnicodeError):
                error_body = {}
            detail = error_body.get("detail") if isinstance(error_body, dict) else None
            if exc.code == 409 and isinstance(detail, dict) and detail.get("error_code") == "task_interrupted":
                raise TaskInterrupted("Module handler settled a task pause or cancellation.") from exc
            if exc.code in {404, 429} or 500 <= exc.code < 600:
                raise RetryableTaskError(f"Module task endpoint is temporarily unavailable (HTTP {exc.code}).") from exc
            raise PermanentTaskError(f"Module task endpoint rejected the request (HTTP {exc.code}).") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise RetryableTaskError("Module task endpoint could not be reached.") from exc
        if len(raw) > 1_000_000:
            raise PermanentTaskError("Module task endpoint response exceeded the size limit.")
        try:
            envelope = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeError) as exc:
            raise PermanentTaskError("Module task endpoint returned invalid JSON.") from exc
        if (
            not isinstance(envelope, dict)
            or envelope.get("contract_version") != 1
            or not isinstance(envelope.get("result"), dict)
        ):
            raise PermanentTaskError("Module task endpoint returned an invalid versioned result envelope.")
        return envelope["result"]


@dataclass
class TaskContext:
    task_id: int
    worker_id: str
    lease_epoch: int
    checkpoint_data: dict[str, Any] | None = None
    lease_seconds: int = 300
    queue_api: Any | None = None

    def _queue_api(self):
        return self.queue_api or default_task_manager

    def assert_current(
        self,
        connection=None,
        *,
        expected_task_type: str | None = None,
        expected_payload: dict[str, Any] | None = None,
    ) -> None:
        """Validate ownership against the Task Runtime database, never a caller DB."""
        if (expected_task_type is None) != (expected_payload is None):
            raise ValueError("expected_task_type and expected_payload must be supplied together.")
        owned = self._queue_api().get_owned_task(
            self.task_id, self.worker_id, lease_epoch=self.lease_epoch
        )
        if expected_task_type is not None:
            if owned["task_type"] != expected_task_type or owned["payload"] != expected_payload:
                raise TaskManagerError("Task ownership contract does not match the requested domain mutation.")
        if owned["status"] != "running":
            raise TaskInterrupted(f"Task ownership is active but control state is {owned['status']!r}.")

    @contextmanager
    def mutation_guard(
        self, *, expected_task_type: str, expected_payload: dict[str, Any]
    ):
        """Guard a domain transaction and translate cooperative controls to TaskInterrupted."""
        from ..mutation_guard import mutation_guard

        try:
            with mutation_guard(
                task_id=self.task_id,
                worker_id=self.worker_id,
                lease_epoch=self.lease_epoch,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
                owned_task_provider=self._queue_api().get_owned_task,
            ) as assert_current:
                yield assert_current
        except TaskManagerError as exc:
            if str(exc) != "Task mutation guard requires an actively running task.":
                raise
            status = self.control_status()
            if status in {"pause_requested", "cancel_requested"}:
                self.checkpoint(self.checkpoint_data or {})
            raise

    def checkpoint(self, value: dict[str, Any]) -> dict[str, Any]:
        saved = self._queue_api().save_checkpoint(self.task_id, self.worker_id, value, lease_epoch=self.lease_epoch)
        self.checkpoint_data = saved["checkpoint"]
        if saved["status"] == "paused":
            raise TaskInterrupted("Task paused at checkpoint.")
        if saved["status"] == "cancelled":
            raise TaskInterrupted("Task cancelled at checkpoint.")
        return saved

    def control_status(self) -> str:
        return self._queue_api().get_worker_control(self.task_id, self.worker_id, lease_epoch=self.lease_epoch)

    def heartbeat(self) -> dict[str, Any]:
        status = self.control_status()
        if status != "running":
            self.checkpoint(self.checkpoint_data or {})
        return self._queue_api().renew_lease(
            self.task_id, self.worker_id, lease_epoch=self.lease_epoch, lease_seconds=self.lease_seconds
        )


class TaskWorker:
    """Execute one task from a strict registry of application-owned handlers."""

    def __init__(
        self,
        worker_id: str,
        handlers: dict[str, TaskHandler],
        *,
        lease_seconds: int = 300,
        restrict_task_types: bool = False,
        exclude_task_types: tuple[str, ...] | None = None,
        queue_api: Any = default_task_manager,
        usage_capture: Callable[[int], Any] | None = None,
    ) -> None:
        if not isinstance(worker_id, str) or not worker_id.strip():
            raise ValueError("worker_id must be a non-empty string.")
        if isinstance(lease_seconds, bool) or not isinstance(lease_seconds, int) or lease_seconds < 1:
            raise ValueError("lease_seconds must be a positive integer.")
        def is_http_endpoint_spec(value: Any) -> bool:
            return (
                isinstance(value, dict)
                and "url" in value
                and set(value).issubset({"url", "token_env", "timeout_seconds"})
                and isinstance(value.get("url"), str)
            )

        if not isinstance(handlers, dict) or not handlers or any(
            not isinstance(key, str) or not key.strip()
            or not (callable(value) or isinstance(value, HTTPTaskEndpoint) or is_http_endpoint_spec(value))
            for key, value in handlers.items()
        ):
            raise ValueError("handlers must map task types to callables or HTTP endpoint configuration.")
        required_queue_methods = (
            "claim_next_task", "renew_lease", "save_checkpoint",
            "get_worker_control", "get_owned_task", "complete_task", "fail_task",
        )
        if any(not callable(getattr(queue_api, name, None)) for name in required_queue_methods):
            raise ValueError("queue_api does not implement the Task Runtime worker contract.")
        if usage_capture is not None and not callable(usage_capture):
            raise ValueError("usage_capture must be callable when provided.")
        self.worker_label = worker_id.strip()
        self.worker_id = f"{self.worker_label}:{uuid.uuid4().hex}"
        if exclude_task_types is not None and (
            not isinstance(exclude_task_types, tuple) or not exclude_task_types
            or any(not isinstance(item, str) or not item.strip() for item in exclude_task_types)
        ):
            raise ValueError("exclude_task_types must be a non-empty tuple of non-empty strings.")
        self.handlers = {
            key: (
                _HTTPTaskHandler(
                    value if isinstance(value, HTTPTaskEndpoint) else HTTPTaskEndpoint(**value),
                    task_type=key,
                )
                if isinstance(value, HTTPTaskEndpoint) or is_http_endpoint_spec(value)
                else value
            )
            for key, value in handlers.items()
        }
        self.lease_seconds = lease_seconds
        self.restrict_task_types = bool(restrict_task_types)
        self.exclude_task_types = exclude_task_types
        self.queue_api = queue_api
        self.usage_capture = usage_capture or (lambda _task_id: nullcontext())

    def _create_heartbeat_thread(
        self, context: TaskContext, stop_event: threading.Event
    ) -> threading.Thread:
        """Create a separately patchable heartbeat thread for deterministic failure tests."""
        return threading.Thread(
            target=self._maintain_lease,
            args=(context, stop_event),
            name=f"{self.worker_id}-lease-{context.task_id}",
            daemon=True,
        )

    def _maintain_lease(self, context: TaskContext, stop_event: threading.Event) -> None:
        """Renew a running task lease while its handler is doing long-running work."""
        interval = max(0.05, min(30.0, self.lease_seconds / 3))
        # A transient SQLite lock must not silently disable lease renewal. Retry
        # operational storage failures only while the last known lease can remain
        # valid; ownership loss and unexpected programming errors still stop it.
        lease_deadline = time.monotonic() + self.lease_seconds
        while True:
            remaining = lease_deadline - time.monotonic()
            if remaining <= 0:
                logger.error(
                    "Task lease heartbeat stopped after its renewal deadline for task %s.",
                    context.task_id,
                )
                return
            if stop_event.wait(min(interval, remaining)):
                return
            if time.monotonic() >= lease_deadline:
                logger.error(
                    "Task lease heartbeat stopped after its renewal deadline for task %s.",
                    context.task_id,
                )
                return
            try:
                # Do not extend a lease after pause/cancel has been requested. If the
                # handler cannot reach a checkpoint, expiry lets the queue settle it.
                if context.control_status() != "running":
                    return
                renewal_started_at = time.monotonic()
                self.queue_api.renew_lease(
                    context.task_id, context.worker_id,
                    lease_epoch=context.lease_epoch, lease_seconds=self.lease_seconds
                )
                # Start the local deadline before the DB call so slow commits do
                # not make the in-memory lease window more generous than SQLite's.
                lease_deadline = renewal_started_at + self.lease_seconds
            except TaskManagerError:
                # Ownership loss or a control-state transition ends heartbeat ownership.
                return
            except sqlite3.OperationalError as exc:
                if not _is_transient_sqlite_lock_error(exc):
                    logger.exception(
                        "Task lease heartbeat stopped after a non-retryable SQLite operational error for task %s.",
                        context.task_id,
                    )
                    return
                # Retry genuine BUSY/LOCKED failures only until the last known
                # lease deadline; permanent storage failures must fail closed now.
                logger.warning(
                    "Task lease heartbeat encountered a transient SQLite lock; retrying before expiry for task %s.",
                    context.task_id,
                    exc_info=True,
                )
            except Exception:
                logger.exception("Task lease heartbeat failed for task %s", context.task_id)
                return

    def run_once(self) -> bool:
        """Claim and process one task. Return False only when no task is ready."""
        claim_options: dict[str, Any] = {"lease_seconds": self.lease_seconds}
        if self.restrict_task_types:
            claim_options["task_types"] = tuple(self.handlers)
        if self.exclude_task_types is not None:
            claim_options["exclude_task_types"] = self.exclude_task_types
        task = self.queue_api.claim_next_task(self.worker_id, **claim_options)
        if task is None:
            return False

        handler = self.handlers.get(task["task_type"])
        if handler is None:
            self.queue_api.fail_task(
                task["id"],
                self.worker_id,
                f"No registered handler for task type: {task['task_type']}",
                lease_epoch=int(task["lease_epoch"]),
                retry=False,
            )
            return True

        context = TaskContext(
            task_id=task["id"],
            worker_id=self.worker_id,
            lease_epoch=int(task["lease_epoch"]),
            checkpoint_data=task["checkpoint"],
            lease_seconds=self.lease_seconds,
            queue_api=self.queue_api,
        )
        heartbeat_stop = threading.Event()
        try:
            heartbeat_thread = self._create_heartbeat_thread(context, heartbeat_stop)
            heartbeat_thread.start()
        except Exception as exc:
            # A task has already been claimed at this point. If the OS refuses
            # to start the lease heartbeat, do not execute a potentially long
            # handler without ownership renewal or strand the task until expiry.
            heartbeat_stop.set()
            try:
                self.queue_api.fail_task(
                    task["id"],
                    self.worker_id,
                    f"HeartbeatStartupError: {type(exc).__name__}: {exc}",
                    lease_epoch=int(task["lease_epoch"]),
                    retry=True,
                )
            except Exception:
                # If storage is unavailable too, the durable lease expiry remains
                # the final recovery mechanism; keep the worker loop alive.
                logger.exception(
                    "Could not settle task %s after heartbeat thread startup failed.",
                    task["id"],
                )
            return True
        try:
            with self.usage_capture(task["id"]):
                result = handler(task["payload"], task["checkpoint"], context)
            if not isinstance(result, dict):
                raise TypeError("Task handlers must return a JSON object.")
            control = context.control_status()
            if control != "running":
                context.checkpoint(context.checkpoint_data or {})
                return True
            self.queue_api.complete_task(task["id"], self.worker_id, result, lease_epoch=context.lease_epoch)
        except TaskInterrupted:
            # Checkpoint settled a pause/cancel request; do not overwrite that state.
            return True
        except TaskManagerError:
            # A pause/cancel request can race with completion. Settle it if this
            # worker still owns a valid lease; otherwise leave state to lease recovery.
            try:
                control = context.control_status()
                if control != "running":
                    context.checkpoint(context.checkpoint_data or {})
            except (TaskInterrupted, TaskManagerError):
                pass
            return True
        except Exception as exc:
            try:
                control = context.control_status()
                if control != "running":
                    context.checkpoint(context.checkpoint_data or {})
                else:
                    self.queue_api.fail_task(
                        task["id"],
                        self.worker_id,
                        f"{type(exc).__name__}: {exc}",
                        lease_epoch=context.lease_epoch,
                        retry=is_retryable_task_error(exc),
                    )
            except (TaskInterrupted, TaskManagerError):
                # Control requests and lease loss take precedence over failure writes.
                pass
        finally:
            heartbeat_stop.set()
            heartbeat_thread.join(timeout=max(0.1, min(1.0, self.lease_seconds / 3)))
        return True
