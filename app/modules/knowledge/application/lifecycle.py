"""Knowledge-owned periodic factual-knowledge maintenance lifecycle."""
from __future__ import annotations

import logging
import math
import threading

from ..infrastructure.maintenance_client import maintain_factual_knowledge as _maintain_factual_knowledge

logger = logging.getLogger(__name__)
_lock = threading.RLock()
_stop_event: threading.Event | None = None
_thread: threading.Thread | None = None
_interval_seconds: float | None = None


def maintain_once() -> int:
    """Run one bounded factual-maintenance pass and leave failures for the next interval."""
    try:
        completed = _maintain_factual_knowledge(
            source_check_limit=2,
            extension_days=30,
            deadline_limit=100,
        )
        if completed:
            logger.info("Knowledge completed %s factual maintenance operation(s).", completed)
        return completed
    except Exception:
        logger.exception("Knowledge factual maintenance failed; it will retry next interval.")
        return 0


def _maintenance_loop(stop_event: threading.Event, interval_seconds: float) -> None:
    while not stop_event.wait(interval_seconds):
        maintain_once()


def start_maintenance(*, interval_seconds: float = 60.0) -> None:
    """Start the Knowledge scheduler; the first pass runs after one full interval."""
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
                raise RuntimeError("Knowledge maintenance is still stopping; refusing to overlap schedulers.")
            if _interval_seconds != interval:
                raise RuntimeError("Knowledge maintenance is already running with a different interval.")
            return
        stop_event = threading.Event()
        thread = threading.Thread(
            target=_maintenance_loop,
            args=(stop_event, interval),
            name="knowledge-maintenance",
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
    """Stop the Knowledge scheduler and report whether it exited before the deadline."""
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
    """Return whether Knowledge maintenance is actively running."""
    with _lock:
        return (
            _thread is not None
            and _thread.is_alive()
            and _stop_event is not None
            and not _stop_event.is_set()
        )
