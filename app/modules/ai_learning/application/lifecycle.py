"""AI Learning-owned startup recovery and periodic orphan-recovery lifecycle."""
from __future__ import annotations

import logging
import math
import threading

from ..domain import config


def _browser_automation():
    """Import the browser adapter only when lifecycle work actually needs it."""
    from ..adapters import browser_automation

    return browser_automation

logger = logging.getLogger(__name__)
_lock = threading.RLock()
_stop_event: threading.Event | None = None
_thread: threading.Thread | None = None
_interval_seconds: float | None = None


def maintain_once() -> bool:
    """Recover durable AI Learning work only when the feature gate and watchdog allow it."""
    try:
        if not config.is_enabled() or not _browser_automation().watchdog_has_work():
            return False
        result = _browser_automation().recover_orphaned_runs()
        return result.get("status") not in {"idle", "disabled", "shutting_down"}
    except Exception:
        logger.exception("AI Learning orphan recovery failed; it will retry next interval.")
        return False


def _maintenance_loop(stop_event: threading.Event, interval_seconds: float) -> None:
    while not stop_event.wait(interval_seconds):
        maintain_once()


def start_maintenance(*, interval_seconds: float = 60.0) -> None:
    """Recover persisted work once, then supervise orphan recovery on a module-owned thread."""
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
                raise RuntimeError("AI Learning maintenance is still stopping; refusing to overlap schedulers.")
            if _interval_seconds != interval:
                raise RuntimeError("AI Learning maintenance is already running with a different interval.")
            return
        if config.is_enabled():
            try:
                _browser_automation().recover_pending_runs()
            except Exception:
                logger.exception("AI Learning startup recovery failed; the watchdog will retry next interval.")
        stop_event = threading.Event()
        thread = threading.Thread(
            target=_maintenance_loop,
            args=(stop_event, interval),
            name="ai-learning-maintenance",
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
    """Stop the scheduler and the module-owned browser worker."""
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
        if stop_event is not None:
            stop_event.set()
    browser_stopped = True
    try:
        _browser_automation().stop_browser_automation()
    except Exception:
        browser_stopped = False
        logger.exception("AI Learning browser worker did not stop cleanly.")
    if thread is None:
        return browser_stopped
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
    return browser_stopped


def maintenance_running() -> bool:
    """Return whether the AI Learning maintenance scheduler is active."""
    with _lock:
        return (
            _thread is not None
            and _thread.is_alive()
            and _stop_event is not None
            and not _stop_event.is_set()
        )
