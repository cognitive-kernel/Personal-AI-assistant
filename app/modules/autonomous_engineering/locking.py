"""Portable cross-platform exclusive file locking for module-owned state."""
from __future__ import annotations

import math
import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def _validate_lock_timeout(timeout_seconds: float) -> float:
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("File-lock timeout must be a finite non-negative number.")
    try:
        timeout = float(timeout_seconds)
    except (OverflowError, ValueError) as exc:
        raise ValueError("File-lock timeout must be a finite non-negative number.") from exc
    if not math.isfinite(timeout) or timeout < 0:
        raise ValueError("File-lock timeout must be a finite non-negative number.")
    return timeout


@contextmanager
def exclusive_file_lock(
    lock_path: Path,
    *,
    timeout_seconds: float,
    timeout_message: str,
    create: bool = True,
) -> Iterator[None]:
    """Acquire an OS-managed exclusive byte-zero lock, released on process exit."""
    timeout = _validate_lock_timeout(timeout_seconds)
    path = Path(lock_path)
    if create:
        path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + timeout

    if path.is_symlink():
        raise OSError("State lock cannot be a symbolic link.")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    if create:
        flags |= os.O_CREAT
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "r+b") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
            raise OSError("State lock must be a regular file.")
        if create and info.st_size == 0:
            handle.write(b"\0")
            handle.flush()

        if os.name == "nt":
            import msvcrt

            while True:
                handle.seek(0)
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError(timeout_message) from exc
                    time.sleep(min(0.05, remaining))
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            return

        import fcntl

        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as exc:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(timeout_message) from exc
                time.sleep(min(0.05, remaining))
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)

