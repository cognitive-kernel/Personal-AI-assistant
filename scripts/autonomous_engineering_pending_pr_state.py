from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
from urllib.parse import urlsplit
from pathlib import Path
from typing import Any, Callable

try:
    from .autonomous_engineering_state_lock import durable_state_lock
    from .autonomous_engineering_state_paths import execution_state_directory
except ImportError:  # Direct script execution from the scripts directory.
    from autonomous_engineering_state_lock import durable_state_lock
    from autonomous_engineering_state_paths import execution_state_directory

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from app.modules.autonomous_engineering.domain.task_owner import owner_fence, task_digest, validate_owner_record


def autonomous_state_directory() -> Path:
    """Return the shared local state root for durable task and PR records."""
    return execution_state_directory()


def pending_pr_path() -> Path:
    return autonomous_state_directory() / "pending-autonomous-pr.json"


def save_pending_pr_unlocked(value: dict[str, Any], repo: str, state_directory: Path | None = None) -> None:
    """Validate and atomically replace the pending PR record; caller owns the state lock."""
    string_fields = ("url", "head_sha", "base_sha", "branch", "run_id")
    if (
        not isinstance(value, dict)
        or isinstance(value.get("number"), bool)
        or not isinstance(value.get("number"), int)
        or value["number"] < 1
        or any(not isinstance(value.get(key), str) or not value[key] for key in string_fields)
        or isinstance(value.get("task"), bool)
        or not isinstance(value.get("task"), int)
        or value["task"] < 1
        or not re.fullmatch(r"[0-9a-f]{40}", value["head_sha"])
        or not re.fullmatch(r"[0-9a-f]{40}", value["base_sha"])
        or not value["branch"].startswith("codex/local-engineering-")
        or value["url"] != f"https://github.com/{repo}/pull/{value['number']}"
    ):
        raise RuntimeError("Refusing to persist invalid pending PR metadata.")
    root = state_directory or autonomous_state_directory()
    if "task_owner_fence" in value:
        fence = _validate_task_owner_fence(value["task_owner_fence"])
        task_path = root / "pending-manual-task.txt"
        if not task_path.is_file():
            raise RuntimeError("A task fencing token cannot be stored without its durable task.")
        _task, _owner_raw, owner = _read_current_task_owner(root)
        if owner_fence(owner) != fence:
            raise RuntimeError("Refusing to persist a PR for a different task owner epoch.")
        if fence["lease_expires_at"] <= time.time():
            raise RuntimeError("Refusing to persist a PR with an expired task ownership lease.")
    elif (root / "pending-manual-task.txt").exists() or (root / "pending-manual-task-owner.json").exists():
        raise RuntimeError("A durable task requires an explicit owner fencing token in its PR record.")
    path = (state_directory / "pending-autonomous-pr.json") if state_directory is not None else pending_pr_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(value, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _cleanup_marker_path(state_dir: Path) -> Path:
    return state_dir / "pending-state-cleanup.json"


def _validate_task_owner_fence(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise RuntimeError("Pending PR is missing its task ownership fencing token.")
    required = ("task_sha256", "created_at", "owner_run_id", "owner_attempt", "lease_epoch", "lease_expires_at")
    if (
        any(key not in value for key in required)
        or not isinstance(value.get("task_sha256"), str)
        or not re.fullmatch(r"[0-9a-f]{64}", value["task_sha256"])
        or not isinstance(value.get("owner_run_id"), str)
        or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", value["owner_run_id"])
        or isinstance(value.get("created_at"), bool)
        or not isinstance(value.get("created_at"), (int, float))
        or not math.isfinite(float(value["created_at"]))
        or float(value["created_at"]) <= 0
        or isinstance(value.get("owner_attempt"), bool)
        or not isinstance(value.get("owner_attempt"), int)
        or value["owner_attempt"] < 1
        or isinstance(value.get("lease_epoch"), bool)
        or not isinstance(value.get("lease_epoch"), int)
        or not 1 <= value["lease_epoch"] <= (1 << 63) - 1
        or isinstance(value.get("lease_expires_at"), bool)
        or not isinstance(value.get("lease_expires_at"), (int, float))
        or not math.isfinite(float(value["lease_expires_at"]))
        or float(value["lease_expires_at"]) <= 0
    ):
        raise RuntimeError("Pending PR task ownership fencing token is invalid.")
    return {
        "task_sha256": value["task_sha256"],
        "created_at": float(value["created_at"]),
        "owner_run_id": value["owner_run_id"],
        "owner_attempt": value["owner_attempt"],
        "lease_epoch": value["lease_epoch"],
        "lease_expires_at": float(value["lease_expires_at"]),
    }


def _read_current_task_owner(state_dir: Path) -> tuple[str, bytes, dict[str, Any]]:
    task_path = state_dir / "pending-manual-task.txt"
    owner_path = state_dir / "pending-manual-task-owner.json"
    try:
        task = task_path.read_bytes().decode("utf-8")
        owner_raw = owner_path.read_bytes()
        owner_value = json.loads(owner_raw.decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise RuntimeError("Pending task and owner cannot be read for fencing validation.") from exc
    owner = validate_owner_record(owner_value, task)
    return task, owner_raw, owner


def _write_cleanup_marker_unlocked(state_dir: Path, expected_pr: dict[str, Any]) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    marker = _cleanup_marker_path(state_dir)
    raw_fence = expected_pr.get("task_owner_fence")
    expected_fence = _validate_task_owner_fence(raw_fence) if raw_fence is not None else None
    task_path = state_dir / "pending-manual-task.txt"
    owner_path = state_dir / "pending-manual-task-owner.json"
    if expected_fence is None:
        if task_path.exists() or owner_path.exists():
            raise RuntimeError("An unowned PR cannot authorize deletion of durable task state.")
        owner_raw = None
    else:
        task, owner_raw, owner = _read_current_task_owner(state_dir)
        if owner_fence(owner) != expected_fence:
            raise RuntimeError("Task owner fencing epoch changed before cleanup; preserving all state.")
        if expected_fence["lease_expires_at"] <= time.time():
            raise RuntimeError("Task owner lease expired before post-merge cleanup; a new owner must resume it.")
    current_pr = load_pending_pr_unlocked(state_dir)
    identity = ("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")
    current_fence = current_pr.get("task_owner_fence") if current_pr is not None else None
    if (
        current_pr is None
        or any(current_pr.get(field) != expected_pr.get(field) for field in identity)
        or current_fence != raw_fence
    ):
        raise RuntimeError("Pending PR no longer owns this task fencing epoch; preserving all state.")

    record = {
        "schema_version": 2,
        "operation": "clear_after_verified_post_merge",
        "run_id": expected_fence["owner_run_id"] if expected_fence is not None else expected_pr["run_id"],
        "created_at": time.time(),
        "task_owner_fence": expected_fence,
        "owner_sha256": hashlib.sha256(owner_raw).hexdigest() if owner_raw is not None else None,
        "pending_pr": {key: current_pr[key] for key in identity},
    }
    temporary = marker.with_name(marker.name + f".{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(marker)
    finally:
        temporary.unlink(missing_ok=True)

def recover_pending_state_cleanup_unlocked(state_dir: Path) -> bool:
    """Resume an accepted post-merge cleanup without deleting a newer task owner."""
    marker = _cleanup_marker_path(state_dir)
    try:
        raw = marker.read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise RuntimeError("Pending-state cleanup marker is unreadable; preserving all state.") from exc
    try:
        record = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError("Pending-state cleanup marker is malformed; preserving all state.") from exc
    schema = record.get("schema_version") if isinstance(record, dict) else None
    if (
        not isinstance(record, dict)
        or isinstance(schema, bool)
        or schema not in {1, 2}
        or record.get("operation") != "clear_after_verified_post_merge"
        or not isinstance(record.get("run_id"), str)
        or not record["run_id"]
        or isinstance(record.get("created_at"), bool)
        or not isinstance(record.get("created_at"), (int, float))
        or not math.isfinite(float(record["created_at"]))
        or record["created_at"] <= 0
    ):
        raise RuntimeError("Pending-state cleanup marker violates schema v1/v2; preserving all state.")

    if schema == 1:
        legacy_task_path = state_dir / "pending-manual-task.txt"
        legacy_owner_path = state_dir / "pending-manual-task-owner.json"
        legacy_pr_path = state_dir / "pending-autonomous-pr.json"
        if legacy_task_path.exists() or legacy_owner_path.exists():
            raise RuntimeError(
                "Legacy cleanup marker has no task fencing proof; preserving task and owner state."
            )
        if legacy_pr_path.exists():
            current_pr = load_pending_pr_unlocked(state_dir)
            if current_pr is None or current_pr.get("run_id") != record["run_id"]:
                raise RuntimeError("Legacy cleanup marker does not match the current PR owner.")
    if schema == 2:
        raw_fence = record.get("task_owner_fence")
        fence = _validate_task_owner_fence(raw_fence) if raw_fence is not None else None
        owner_sha = record.get("owner_sha256")
        pending_identity = record.get("pending_pr")
        identity = ("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")
        if (
            not isinstance(pending_identity, dict)
            or any(key not in pending_identity for key in identity)
            or isinstance(pending_identity.get("number"), bool)
            or not isinstance(pending_identity.get("number"), int)
            or isinstance(pending_identity.get("task"), bool)
            or not isinstance(pending_identity.get("task"), int)
        ):
            raise RuntimeError("Pending-state cleanup marker fencing evidence is invalid; preserving all state.")

        task_path = state_dir / "pending-manual-task.txt"
        owner_path = state_dir / "pending-manual-task-owner.json"
        pr_path = state_dir / "pending-autonomous-pr.json"
        task_exists, owner_exists, pr_exists = task_path.exists(), owner_path.exists(), pr_path.exists()
        if fence is None:
            if owner_sha is not None or task_exists or owner_exists:
                raise RuntimeError("Unowned PR cleanup cannot delete task or owner metadata.")
        else:
            if not isinstance(owner_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", owner_sha):
                raise RuntimeError("Cleanup owner hash is invalid; preserving all state.")
            if task_exists and not owner_exists:
                raise RuntimeError("Cleanup found a task without its owner fence; preserving all state.")
            if task_exists:
                try:
                    task_value = task_path.read_bytes().decode("utf-8")
                except (OSError, UnicodeError) as exc:
                    raise RuntimeError("Cleanup task is unreadable; preserving all state.") from exc
                if task_digest(task_value) != fence["task_sha256"]:
                    raise RuntimeError("Cleanup task digest changed after authorization; preserving all state.")
            if owner_exists:
                try:
                    owner_raw = owner_path.read_bytes()
                except OSError as exc:
                    raise RuntimeError("Cleanup owner metadata is unreadable; preserving all state.") from exc
                if hashlib.sha256(owner_raw).hexdigest() != owner_sha:
                    raise RuntimeError("Cleanup owner fencing record changed after authorization; preserving all state.")
                if task_exists:
                    _task, _raw, owner = _read_current_task_owner(state_dir)
                    if owner_fence(owner) != fence:
                        raise RuntimeError("Cleanup owner epoch changed after authorization; preserving all state.")
        if pr_exists:
            current_pr = load_pending_pr_unlocked(state_dir)
            if (
                current_pr is None
                or any(current_pr.get(key) != pending_identity.get(key) for key in identity)
                or current_pr.get("task_owner_fence") != raw_fence
            ):
                raise RuntimeError("Cleanup PR ownership changed after authorization; preserving all state.")

    for filename in (
        "pending-autonomous-pr.json",
        "pending-manual-task.txt",
        "pending-manual-task-owner.json",
    ):
        (state_dir / filename).unlink(missing_ok=True)
    marker.unlink(missing_ok=True)
    return True

def recover_pending_state_cleanup() -> bool:
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        return recover_pending_state_cleanup_unlocked(state_dir)


def save_pending_pr(value: dict[str, Any], repo: str) -> None:
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        recover_pending_state_cleanup_unlocked(state_dir)
        save_pending_pr_unlocked(value, repo)


def _valid_pending_pr_url(url: Any, number: int) -> bool:
    if not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url)
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and parsed.netloc == "github.com"
        and parsed.username is None
        and parsed.password is None
        and not parsed.query
        and not parsed.fragment
        and re.fullmatch(
            r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/pull/[1-9][0-9]*",
            parsed.path,
        ) is not None
        and parsed.path.endswith(f"/pull/{number}")
    )


def load_pending_pr_unlocked(state_directory: Path | None = None) -> dict[str, Any] | None:
    path = (state_directory / "pending-autonomous-pr.json") if state_directory is not None else pending_pr_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise RuntimeError("Pending PR state is unreadable; preserving it and refusing a new task.") from exc
    try:
        value = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError("Pending PR state is unreadable; preserving it and refusing a new task.") from exc
    required = ("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")
    if (
        not isinstance(value, dict)
        or isinstance(value.get("number"), bool)
        or not isinstance(value.get("number"), int)
        or value["number"] < 1
        or any(not isinstance(value.get(key), str) or not value[key] for key in required if key not in {"number", "task"})
        or isinstance(value.get("task"), bool)
        or not isinstance(value.get("task"), int)
        or value["task"] < 1
        or not re.fullmatch(r"[0-9a-f]{40}", str(value.get("head_sha", "")))
        or not re.fullmatch(r"[0-9a-f]{40}", str(value.get("base_sha", "")))
        or not str(value.get("branch", "")).startswith("codex/local-engineering-")
        or not _valid_pending_pr_url(value.get("url"), value["number"])
    ):
        raise RuntimeError("Pending PR state violates its durable contract; preserving it and refusing a new task.")
    if "task_owner_fence" in value:
        _validate_task_owner_fence(value["task_owner_fence"])
    return value


def load_pending_pr() -> dict[str, Any] | None:
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        recover_pending_state_cleanup_unlocked(state_dir)
        return load_pending_pr_unlocked()


def clear_pending_pr(*, expected_pr: dict[str, Any]) -> None:
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        current = load_pending_pr_unlocked(state_dir)
        fence = _validate_task_owner_fence(expected_pr.get("task_owner_fence"))
        identity = ("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")
        if (
            current is None
            or any(current.get(key) != expected_pr.get(key) for key in identity)
            or _validate_task_owner_fence(current.get("task_owner_fence")) != fence
        ):
            raise RuntimeError("Pending PR ownership changed; preserving it.")
        _task, _owner_raw, owner = _read_current_task_owner(state_dir)
        if owner_fence(owner) != fence or fence["lease_expires_at"] <= time.time():
            raise RuntimeError("Pending PR task owner lease or fencing epoch is stale.")
        pending_pr_path().unlink(missing_ok=True)


def clear_pending_task(*, expected_fence: dict[str, Any]) -> None:
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        if load_pending_pr_unlocked(state_dir) is not None:
            raise RuntimeError("A pending PR still owns this task; refusing direct task deletion.")
        fence = _validate_task_owner_fence(expected_fence)
        _task, _owner_raw, owner = _read_current_task_owner(state_dir)
        if owner_fence(owner) != fence or fence["lease_expires_at"] <= time.time():
            raise RuntimeError("Pending task lease or fencing epoch is stale.")
        (state_dir / "pending-manual-task.txt").unlink(missing_ok=True)
        (state_dir / "pending-manual-task-owner.json").unlink(missing_ok=True)


def clear_pending_state(
    *, expected_pr: dict[str, Any] | None = None,
    retire_checkpoint: Callable[[], None] | None = None,
) -> None:
    """Commit cleanup only when the exact PR and live task fencing epoch still match."""
    if expected_pr is None:
        raise RuntimeError("Post-merge cleanup requires the expected PR and task fencing proof.")
    state_dir = autonomous_state_directory()
    with durable_state_lock(state_dir):
        recover_pending_state_cleanup_unlocked(state_dir)
        current = load_pending_pr_unlocked(state_dir)
        identity = ("number", "url", "head_sha", "base_sha", "branch", "run_id", "task")
        raw_fence = expected_pr.get("task_owner_fence")
        expected_fence = _validate_task_owner_fence(raw_fence) if raw_fence is not None else None
        if (
            current is None
            or any(current.get(field) != expected_pr.get(field) for field in identity)
            or current.get("task_owner_fence") != raw_fence
        ):
            raise RuntimeError("Pending PR ownership changed after validation; preserving its state.")
        if expected_fence is None:
            if (state_dir / "pending-manual-task.txt").exists() or (state_dir / "pending-manual-task-owner.json").exists():
                raise RuntimeError("An unowned PR cannot authorize deletion of durable task state.")
        else:
            _task, _owner_raw, owner = _read_current_task_owner(state_dir)
            if owner_fence(owner) != expected_fence:
                raise RuntimeError("Pending task fencing epoch changed after PR validation; preserving its state.")
            if expected_fence["lease_expires_at"] <= time.time():
                raise RuntimeError("Pending task lease expired before cleanup; a new owner must resume it.")
        if retire_checkpoint is not None:
            retire_checkpoint()
        _write_cleanup_marker_unlocked(state_dir, current)
        recover_pending_state_cleanup_unlocked(state_dir)

