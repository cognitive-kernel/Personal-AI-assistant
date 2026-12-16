"""Portable AI-learning evaluation primitives."""
from .config import database_path, is_enabled, retrieval_is_enabled
from . import db
from .evaluation import (
    evaluate_answer, evaluate_dataset, evaluate_language_adherence,
    evaluate_retrieval_case, normalize_text,
)

def start_maintenance(*, interval_seconds: float = 60.0) -> None:
    from .application.lifecycle import start_maintenance as _start

    return _start(interval_seconds=interval_seconds)


def stop_maintenance(*, timeout: float = 5.0) -> bool:
    from .application.lifecycle import stop_maintenance as _stop

    return _stop(timeout=timeout)


def maintenance_running() -> bool:
    from .application.lifecycle import maintenance_running as _running

    return _running()


def maintain_once() -> bool:
    from .application.lifecycle import maintain_once as _maintain

    return _maintain()


__all__ = [
    "evaluate_answer", "evaluate_dataset", "evaluate_language_adherence",
    "evaluate_retrieval_case", "normalize_text", "database_path", "is_enabled", "retrieval_is_enabled", "db",
    "start_maintenance", "stop_maintenance", "maintenance_running", "maintain_once",
]