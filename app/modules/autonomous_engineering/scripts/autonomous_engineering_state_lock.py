"""Module-owned durable state lock entry point."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ..infrastructure.locking import exclusive_file_lock
from ..infrastructure.state import execution_state_directory


@contextmanager
def durable_state_lock(
    state_dir: Path | None = None,
    *,
    timeout_seconds: float = 30.0,
) -> Iterator[None]:
    directory = Path(state_dir) if state_dir is not None else execution_state_directory()
    with exclusive_file_lock(
        directory / "autonomous-durable-state.lock",
        timeout_seconds=timeout_seconds,
        timeout_message="Timed out waiting for the shared durable-state file lock.",
    ):
        yield
