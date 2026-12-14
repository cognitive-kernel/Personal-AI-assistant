"""Remove saved tasks from the active queue under the Runner's ownership locks."""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import tempfile
import time
import sys
from pathlib import Path

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

try:
    from ..infrastructure.checkpoint_lock import checkpoint_store_lock
    from ..infrastructure.execution_lock import repository_execution_lock
    from ..infrastructure.state import durable_state_lock, execution_state_directory
    from ..domain.task_owner import MAX_FENCING_EPOCH, OWNER_FILENAME, validate_owner_record
    from .autonomous_engineering_checkpoint import CHECKPOINT_INDEX_NAME
    from .autonomous_engineering_github import api
    from .autonomous_engineering_pull_requests import find_open_autonomous_pr
except ImportError:  # Direct execution from this module's scripts directory.
    from infrastructure.checkpoint_lock import checkpoint_store_lock
    from infrastructure.execution_lock import repository_execution_lock
    from infrastructure.state import durable_state_lock, execution_state_directory
    from domain.task_owner import MAX_FENCING_EPOCH, OWNER_FILENAME, validate_owner_record
    from autonomous_engineering_checkpoint import CHECKPOINT_INDEX_NAME
    from autonomous_engineering_github import api
    from autonomous_engineering_pull_requests import find_open_autonomous_pr

_LEGACY = {"worktree-checkpoint.json", "worktree-checkpoint.patch", "worktree-checkpoint.stop", "worktree-plan.json"}
_MARKERS = (
    "pending-manual-task.txt", "pending-manual-task-owner.json",
    "pending-autonomous-pr.json", "pending-state-cleanup.json",
)
_SAVED = re.compile(r"(?:worktree-checkpoint-[A-Za-z0-9_-]{1,100}-[1-9]\d*\.(?:patch|json|stop|ready|error)|worktree-plan-[A-Za-z0-9_-]{1,100}-[1-9]\d*\.json)")


def _revoke_pending_task_lease_unlocked(
    state: Path, *, allow_active_lease_revocation: bool,
) -> None:
    task_path = state / "pending-manual-task.txt"
    owner_path = state / OWNER_FILENAME
    task_info = None
    owner_info = None
    for candidate, label in ((task_path, "task"), (owner_path, "owner")):
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            info = None
        if info is not None and (
            not stat.S_ISREG(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
        ):
            raise RuntimeError(f"Pending {label} state is not a regular non-reparse file.")
        if label == "task":
            task_info = info
        else:
            owner_info = info
    if (task_info is None) != (owner_info is None):
        raise RuntimeError("Pending task and owner metadata are incomplete; refusing queue mutation.")
    if task_info is None:
        return
    if task_info.st_size < 1 or task_info.st_size > 8192 or owner_info.st_size > 65536:
        raise RuntimeError("Pending task or owner metadata exceeds its bounded size contract.")
    try:
        task_bytes = task_path.read_bytes()
        owner_bytes = owner_path.read_bytes()
        if len(task_bytes) != task_info.st_size or len(owner_bytes) != owner_info.st_size:
            raise RuntimeError("Pending task ownership changed during the bounded read.")
        task = task_bytes.decode("utf-8")
        owner = json.loads(owner_bytes.decode("utf-8"))
        record = validate_owner_record(owner, task)
    except (OSError, UnicodeError, ValueError, RuntimeError) as exc:
        raise RuntimeError("Pending task ownership cannot be validated; preserving the active queue.") from exc
    now = time.time()
    if now < float(record["claimed_at"]):
        raise RuntimeError("System time is earlier than the task claim; refusing lease-sensitive queue mutation.")
    if record["lease_expires_at"] <= now:
        return
    if not allow_active_lease_revocation:
        raise RuntimeError("Pending task still has a live fencing lease; refusing to retire it.")
    if record["lease_epoch"] >= MAX_FENCING_EPOCH:
        raise RuntimeError("Task fencing epoch is exhausted; refusing queue retirement.")
    # The caller must hold the repository-execution, durable-state, and
    # checkpoint-store locks and have confirmed that every remote run is idle.
    # Advance the fence and expire it before moving the owner into the archive.
    next_epoch = record["lease_epoch"] + 1
    record.update({
        "schema_version": 2,
        "claim_count": next_epoch,
        "lease_epoch": next_epoch,
        "lease_expires_at": now,
    })
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=owner_path.name + ".", suffix=".revoke.tmp", dir=str(state),
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            raw = (json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, owner_path)
        if os.name != "nt":
            directory_fd = os.open(state, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
    finally:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass


def _clear_queue_under_operator_lock(
    state: Path, *, allow_active_lease_revocation: bool,
) -> int:
    """Internal queue retirement; caller must hold repository ownership lock.

    Active lease revocation is reserved for main() after workflow authorization,
    remote-run idleness, and no-open-PR checks have succeeded.
    """
    with durable_state_lock(state, timeout_seconds=2), checkpoint_store_lock(state, timeout_seconds=2):
        # Validate every path before revoking a live owner lease or changing
        # the active checkpoint pointer. This keeps failed preflight read-only.
        saved = sorted(path for path in state.iterdir() if path.name in _LEGACY or _SAVED.fullmatch(path.name))
        for marker in _MARKERS:
            path = state / marker
            if path.exists() or path.is_symlink():
                saved.append(path)
        index = state / CHECKPOINT_INDEX_NAME
        has_index = index.exists() or index.is_symlink()
        for path in [*saved, *([index] if has_index else [])]:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0):
                raise RuntimeError("Queue state contains an unsafe file entry; nothing was removed.")
        _revoke_pending_task_lease_unlocked(
            state, allow_active_lease_revocation=allow_active_lease_revocation,
        )
        if not saved and not has_index:
            return 0
        archive = Path(tempfile.mkdtemp(prefix="retired-engineering-queue-", dir=state))
        if has_index:
            shutil.copyfile(index, archive / index.name)
        replacement = archive / "inactive-index.json"
        replacement.write_text(
            json.dumps({"schema_version": 1, "active": False, "updated_at": time.time()}) + "\n",
            encoding="utf-8",
        )
        os.replace(replacement, index)
        for path in saved:
            os.replace(path, archive / path.name)
        return len(saved)


def clear_queue(state: Path) -> int:
    """Retire queued state only when no live task lease requires revocation."""
    return _clear_queue_under_operator_lock(state, allow_active_lease_revocation=False)


def main() -> None:
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    repo = os.environ.get("GH_REPO", "")
    token = os.environ.get("GH_TOKEN", "").strip()
    if (
        os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or not re.fullmatch(r"[1-9][0-9]{0,23}", run_id)
        or not re.fullmatch(r"[1-9][0-9]{0,5}", attempt)
        or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
        or not token
    ):
        raise RuntimeError("Queue removal requires an authorized main-branch Workflow.")
    with repository_execution_lock(run_id, attempt, record_owner=False):
        if find_open_autonomous_pr(token, repo, api=api):
            raise RuntimeError("An Engineering PR is still open. Resolve it before clearing the queue.")
        count = _clear_queue_under_operator_lock(execution_state_directory(), allow_active_lease_revocation=True)
    print(f"Removed {count} saved Engineering files from the active queue.")


if __name__ == "__main__":
    main()
