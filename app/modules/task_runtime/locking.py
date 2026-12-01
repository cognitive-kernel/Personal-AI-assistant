"""Cross-process mutation lock owned by the Task Runtime module."""
from __future__ import annotations

import errno
import functools
import os
import stat
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator, TypeVar, Any

T = TypeVar("T")
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def lock_path() -> Path:
    from .database import database_path

    configured = os.environ.get("TASK_RUNTIME_LOCK_PATH")
    if configured and configured.strip():
        candidate = Path(configured).expanduser().absolute()
        if candidate.resolve(strict=False) == database_path().resolve(strict=False):
            raise RuntimeError("Task Runtime lock path must be different from its database path.")
        return candidate
    return database_path().with_name("task_runtime.lock")


def _open_lock_file(path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        existing = path.lstat()
    except FileNotFoundError:
        existing = None
    if existing is not None:
        if stat.S_ISLNK(existing.st_mode):
            raise RuntimeError("Task Runtime lock path must not be a symbolic link.")
        if not stat.S_ISREG(existing.st_mode):
            raise RuntimeError("Task Runtime lock path must be a regular file.")
        if getattr(existing, "st_file_attributes", 0) & _REPARSE_POINT:
            raise RuntimeError("Task Runtime lock path must not be a reparse point.")

    flags = os.O_CREAT | os.O_RDWR
    flags |= getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        opened = os.fstat(descriptor)
        if not stat.S_ISREG(opened.st_mode):
            raise RuntimeError("Task Runtime lock handle is not a regular file.")
        if getattr(opened, "st_file_attributes", 0) & _REPARSE_POINT:
            raise RuntimeError("Task Runtime lock handle must not be a reparse point.")
        current = path.lstat()
        if stat.S_ISLNK(current.st_mode) or not stat.S_ISREG(current.st_mode):
            raise RuntimeError("Task Runtime lock path changed during open.")
        if (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino):
            raise RuntimeError("Task Runtime lock path changed during open.")
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


@contextmanager
def mutation_lock(*, poll_interval: float = 0.05) -> Iterator[None]:
    """Acquire an OS-released exclusive byte/file lock across processes."""
    if isinstance(poll_interval, bool) or not isinstance(poll_interval, (int, float)) or poll_interval <= 0:
        raise ValueError("poll_interval must be a positive number.")
    path = lock_path()
    descriptor = _open_lock_file(path)
    acquired = False
    try:
        if os.name == "nt":
            import msvcrt
            while not acquired:
                try:
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                    acquired = True
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    time.sleep(poll_interval)
        else:
            import fcntl
            while not acquired:
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                except BlockingIOError:
                    time.sleep(poll_interval)
        yield
    finally:
        if acquired:
            if os.name == "nt":
                import msvcrt
                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def synchronized(function: Callable[..., T]) -> Callable[..., T]:
    """Serialize a task-state mutation against every other process using this module."""
    @functools.wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> T:
        with mutation_lock():
            return function(*args, **kwargs)
    return wrapped
