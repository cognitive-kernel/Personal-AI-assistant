"""Optional integration ports. The core Chat module never imports sibling modules."""
from __future__ import annotations
from typing import Any, Callable

_candidate_sink: Callable[..., Any] | None = None

def configure_candidate_sink(callback: Callable[..., Any] | None) -> None:
    global _candidate_sink
    _candidate_sink = callback

def capture_candidate(**payload: Any) -> None:
    if _candidate_sink is not None:
        _candidate_sink(**payload)
