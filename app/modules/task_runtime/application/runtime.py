"""Portable worker-thread lifecycle with an injected worker implementation."""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

logger = logging.getLogger("task_runtime")
TaskHandler = Callable[..., Any]


class Worker(Protocol):
    def run_once(self) -> bool: ...


class TaskRuntime:
    """Own worker-thread lifecycle without coupling the scheduler to FastAPI."""

    def __init__(
        self,
        handlers: dict[str, TaskHandler],
        *,
        worker_factory: Callable[..., Worker],
        worker_count: int = 1,
        worker_prefix: str = "task-worker",
        poll_interval: float = 0.5,
        lease_seconds: int = 300,
        maintenance_callback: Callable[[], None] | None = None,
        maintenance_interval: float = 30.0,
        supervisor_interval: float = 1.0,
        restrict_task_types: bool = False,
        exclude_task_types: tuple[str, ...] | None = None,
    ) -> None:
        if isinstance(worker_count, bool) or not isinstance(worker_count, int) or not 1 <= worker_count <= 8:
            raise ValueError("worker_count must be an integer between 1 and 8.")
        if not isinstance(worker_prefix, str) or not worker_prefix.strip():
            raise ValueError("worker_prefix must be a non-empty string.")
        if isinstance(poll_interval, bool) or not isinstance(poll_interval, (int, float)) or not 0.05 <= poll_interval <= 60:
            raise ValueError("poll_interval must be between 0.05 and 60 seconds.")
        if maintenance_callback is not None and not callable(maintenance_callback):
            raise ValueError("maintenance_callback must be callable when provided.")
        if isinstance(maintenance_interval, bool) or not isinstance(maintenance_interval, (int, float)) or not 1 <= maintenance_interval <= 3600:
            raise ValueError("maintenance_interval must be between 1 and 3600 seconds.")
        if isinstance(supervisor_interval, bool) or not isinstance(supervisor_interval, (int, float)) or not 0.05 <= supervisor_interval <= 60:
            raise ValueError("supervisor_interval must be between 0.05 and 60 seconds.")
        if not callable(worker_factory):
            raise ValueError("worker_factory must be callable.")
        self.worker_factory = worker_factory
        # Validate the registry and lease configuration before any threads start.
        self.worker_factory(
            f"{worker_prefix.strip()}-validation", handlers,
            lease_seconds=lease_seconds, exclude_task_types=exclude_task_types,
        )
        self.handlers = dict(handlers)
        self.worker_count = worker_count
        self.worker_prefix = worker_prefix.strip()
        self.poll_interval = float(poll_interval)
        self.lease_seconds = lease_seconds
        self.maintenance_callback = maintenance_callback
        self.maintenance_interval = float(maintenance_interval)
        self.supervisor_interval = float(supervisor_interval)
        self.restrict_task_types = bool(restrict_task_types)
        self.exclude_task_types = exclude_task_types
        self._maintenance_ready = threading.Event()
        self._maintenance_thread: threading.Thread | None = None
        self._supervisor_thread: threading.Thread | None = None
        self._worker_started_at: list[float] = []
        self._stop_event = threading.Event()
        self._threads: list[threading.Thread] = []
        self._lock = threading.Lock()

    def _managed_threads(self) -> list[threading.Thread]:
        threads: list[threading.Thread] = []
        if self._supervisor_thread is not None:
            threads.append(self._supervisor_thread)
        threads.extend(self._threads)
        if self._maintenance_thread is not None:
            threads.append(self._maintenance_thread)
        return threads

    @property
    def is_running(self) -> bool:
        """Return whether any managed thread is still alive."""
        return any(thread.is_alive() for thread in self._managed_threads())

    @property
    def is_supervisor_healthy(self) -> bool:
        """Whether the in-process supervisor and required maintenance loop are alive."""
        if self._stop_event.is_set():
            return False
        if self._supervisor_thread is None or not self._supervisor_thread.is_alive():
            return False
        if self.maintenance_callback is not None:
            return self._maintenance_thread is not None and self._maintenance_thread.is_alive()
        return True

    @property
    def is_healthy(self) -> bool:
        """Return whether all managed threads are alive and shutdown is not pending."""
        if self._stop_event.is_set():
            return False
        if len(self._threads) != self.worker_count or not all(
            thread.is_alive() for thread in self._threads
        ):
            return False
        if self._supervisor_thread is None or not self._supervisor_thread.is_alive():
            return False
        if self.maintenance_callback is None:
            return self._maintenance_thread is None
        return (
            self._maintenance_thread is not None
            and self._maintenance_thread.is_alive()
        )

    def start(self) -> None:
        """Start the configured workers; only a fully healthy start is idempotent."""
        with self._lock:
            if self.is_healthy:
                return
            # A partial runtime must be stopped before replacement threads start.
            # Otherwise a surviving worker could overlap with its replacement and
            # claim work under the same worker identity.
            active_threads = [
                thread for thread in self._managed_threads() if thread.is_alive()
            ]
            if active_threads:
                self._stop_event.set()
                deadline = time.monotonic() + 10.0
                for thread in active_threads:
                    thread.join(max(0.0, deadline - time.monotonic()))
                if any(thread.is_alive() for thread in active_threads):
                    raise RuntimeError(
                        f"Cannot restart task runtime {self.worker_prefix}: "
                        "previous worker threads did not stop."
                    )
            self._threads = []
            self._maintenance_thread = None
            self._supervisor_thread = None
            self._worker_started_at = []
            self._stop_event.clear()
            self._maintenance_ready.clear()
            try:
                for index in range(self.worker_count):
                    worker = self.worker_factory(
                        f"{self.worker_prefix}-{index + 1}",
                        self.handlers,
                        lease_seconds=self.lease_seconds,
                        restrict_task_types=self.restrict_task_types,
                        exclude_task_types=self.exclude_task_types,
                    )
                    thread = threading.Thread(
                        target=self._run_worker,
                        args=(worker,),
                        name=f"{self.worker_prefix}-{index + 1}",
                        daemon=True,
                    )
                    self._threads.append(thread)
                    self._worker_started_at.append(time.monotonic())
                    thread.start()
                self._supervisor_thread = threading.Thread(
                    target=self._run_supervisor,
                    name=f"{self.worker_prefix}-supervisor",
                    daemon=True,
                )
                self._supervisor_thread.start()
                if self.maintenance_callback is not None:
                    self._maintenance_thread = threading.Thread(
                        target=self._run_maintenance,
                        name=f"{self.worker_prefix}-maintenance",
                        daemon=True,
                    )
                    self._maintenance_thread.start()
            except Exception:
                # Thread creation can fail partway through startup (for example,
                # when the OS process/thread limit is reached). Roll back every
                # thread that actually started before exposing the failure so a
                # later startup retry cannot silently leave duplicate workers.
                self._stop_event.set()
                started = [thread for thread in self._threads if thread.is_alive()]
                if self._supervisor_thread is not None and self._supervisor_thread.is_alive():
                    started.append(self._supervisor_thread)
                if self._maintenance_thread is not None and self._maintenance_thread.is_alive():
                    started.append(self._maintenance_thread)
                deadline = time.monotonic() + 5.0
                for thread in started:
                    thread.join(max(0.0, deadline - time.monotonic()))
                self._threads = [thread for thread in self._threads if thread.is_alive()]
                if self._supervisor_thread is not None and not self._supervisor_thread.is_alive():
                    self._supervisor_thread = None
                if self._maintenance_thread is not None and not self._maintenance_thread.is_alive():
                    self._maintenance_thread = None
                logger.exception(
                    "Task runtime %s failed to start completely; started threads were asked to stop.",
                    self.worker_prefix,
                )
                raise

    def _run_supervisor(self) -> None:
        """Restart unexpectedly exited workers with bounded exponential backoff."""
        attempts = [0 for _ in range(self.worker_count)]
        retry_at = [0.0 for _ in range(self.worker_count)]
        while not self._stop_event.wait(self.supervisor_interval):
            with self._lock:
                if self._stop_event.is_set():
                    return
                now = time.monotonic()
                for index, previous in enumerate(self._threads):
                    if previous.is_alive():
                        if now - self._worker_started_at[index] >= 60.0:
                            attempts[index] = 0
                        continue
                    if now < retry_at[index]:
                        continue
                    attempts[index] += 1
                    delay = min(self.poll_interval * (2 ** min(attempts[index] - 1, 10)), 30.0)
                    worker_id = f"{self.worker_prefix}-{index + 1}"
                    try:
                        worker = self.worker_factory(
                            worker_id,
                            self.handlers,
                            lease_seconds=self.lease_seconds,
                            restrict_task_types=self.restrict_task_types,
                            exclude_task_types=self.exclude_task_types,
                        )
                        replacement = threading.Thread(
                            target=self._run_worker,
                            args=(worker,),
                            name=worker_id,
                            daemon=True,
                        )
                        self._threads[index] = replacement
                        self._worker_started_at[index] = now
                        retry_at[index] = now + delay
                        replacement.start()
                        logger.warning(
                            "Task worker %s exited; restarted with backoff %.2fs (attempt %s).",
                            worker_id, delay, attempts[index],
                        )
                    except Exception:
                        retry_at[index] = now + delay
                        logger.exception(
                            "Task worker %s could not be restarted; retrying after %.2fs.",
                            worker_id, delay,
                        )

    def _run_maintenance(self) -> None:
        callback = self.maintenance_callback
        if callback is None:
            return
        while not self._stop_event.is_set():
            # Do not run maintenance until at least one worker poll has completed.
            # claim_next_task() reconciles expired leases before this event is set.
            if not self._maintenance_ready.wait(timeout=self.poll_interval):
                continue
            if self._stop_event.is_set():
                return
            try:
                callback()
            except Exception:
                logger.exception("Task maintenance callback failed; it will retry after the interval.")
            if self._stop_event.wait(self.maintenance_interval):
                return

    def _run_worker(self, worker: Worker) -> None:
        while not self._stop_event.is_set():
            try:
                processed = worker.run_once()
            except Exception:
                logger.exception("Task worker loop failed; it will retry after the poll interval.")
                processed = False
            except (SystemExit, KeyboardInterrupt):
                logger.exception(
                    "Task worker thread %s terminated unexpectedly; supervisor will restart it.",
                    threading.current_thread().name,
                )
                return
            self._maintenance_ready.set()
            if not processed:
                self._stop_event.wait(self.poll_interval)

    def stop(self, *, timeout: float = 10.0) -> bool:
        """Request shutdown and wait up to timeout seconds for active handlers."""
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout < 0:
            raise ValueError("timeout must be a non-negative number.")
        with self._lock:
            self._stop_event.set()
            threads = self._managed_threads()
        # Join against a shared monotonic deadline so total shutdown time is bounded.
        end = time.monotonic() + timeout
        for thread in threads:
            remaining = max(0.0, end - time.monotonic())
            thread.join(remaining)
        stopped = not self.is_running
        if not stopped:
            logger.warning("Task runtime shutdown timed out; worker or maintenance threads are still active.")
        return stopped
