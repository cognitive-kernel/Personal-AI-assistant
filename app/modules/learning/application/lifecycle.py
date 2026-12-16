"""Learning-owned periodic reconciliation and browser/curriculum maintenance."""
from __future__ import annotations

import logging
import math
import threading

from . import browser_learning, curriculum_tasks, task_lifecycle

logger = logging.getLogger(__name__)
_lock = threading.RLock()
_stop_event: threading.Event | None = None
_thread: threading.Thread | None = None
_interval_seconds: float | None = None


def maintain_once() -> None:
    """Run each Learning maintenance concern independently."""
    try:
        reconciled = task_lifecycle.reconcile_queued_learning_tasks()
        if reconciled:
            logger.info("Learning reconciled %s queued task(s).", reconciled)
    except Exception:
        logger.exception("Learning queued-task reconciliation failed; it will retry.")

    try:
        release_watch = curriculum_tasks.maintain_release_watch(limit=3)
        if release_watch.get("queued"):
            logger.info(
                "Learning release monitor queued %s new curriculum version(s).",
                release_watch["queued"],
            )
    except Exception:
        logger.exception("Learning release monitoring failed; it will retry.")

    try:
        browser_learning.recover_interrupted_courses()
    except Exception:
        logger.exception("Learning browser-course recovery failed; it will retry.")

    try:
        browser_learning.dispatch_next_course()
    except Exception:
        logger.exception("Learning browser-course dispatch failed; it will retry.")


def _maintenance_loop(stop_event: threading.Event, interval_seconds: float) -> None:
    # Host startup performs the one-time crash-window reconciliation and browser
    # recovery before the HTTP server begins accepting requests. Periodic work
    # starts after one interval so module-owned HTTP clients target a live Host API.
    while not stop_event.wait(interval_seconds):
        maintain_once()


def start_maintenance(*, interval_seconds: float = 60.0) -> None:
    """Start periodic Learning maintenance; the first periodic pass follows one interval."""
    global _stop_event, _thread, _interval_seconds
    if (
        isinstance(interval_seconds, bool)
        or not isinstance(interval_seconds, (int, float))
        or not math.isfinite(float(interval_seconds))
        or not 0.05 <= float(interval_seconds) <= 86400
    ):
        raise ValueError("interval_seconds must be between 0.05 and 86400 seconds.")
    interval = float(interval_seconds)
    with _lock:
        if _thread is not None and _thread.is_alive():
            if _stop_event is not None and _stop_event.is_set():
                raise RuntimeError("Learning maintenance is still stopping; refusing to overlap schedulers.")
            if _interval_seconds != interval:
                raise RuntimeError("Learning maintenance is already running with a different interval.")
            return
        stop_event = threading.Event()
        thread = threading.Thread(
            target=_maintenance_loop,
            args=(stop_event, interval),
            name="learning-maintenance",
            daemon=True,
        )
        _stop_event = stop_event
        _thread = thread
        _interval_seconds = interval
        try:
            thread.start()
        except Exception:
            _stop_event = None
            _thread = None
            _interval_seconds = None
            raise


def stop_maintenance(*, timeout: float = 5.0) -> bool:
    """Stop Learning maintenance and report whether it exited before the deadline."""
    global _stop_event, _thread, _interval_seconds
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(float(timeout))
        or timeout < 0
    ):
        raise ValueError("timeout must be a finite non-negative number.")
    with _lock:
        thread = _thread
        stop_event = _stop_event
        if thread is None:
            return True
        if stop_event is not None:
            stop_event.set()
    if thread is threading.current_thread():
        return False
    thread.join(float(timeout))
    if thread.is_alive():
        return False
    with _lock:
        if _thread is thread:
            _thread = None
            _stop_event = None
            _interval_seconds = None
    return True


def maintenance_running() -> bool:
    """Return whether the Learning maintenance scheduler is actively running."""
    with _lock:
        return (
            _thread is not None
            and _thread.is_alive()
            and _stop_event is not None
            and not _stop_event.is_set()
        )
