from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
# A worker cannot own a manual task longer than the six-hour controller job.
# Deriving expiry from claimed_at also covers already persisted v1 records.
WORKFLOW_LEASE_SECONDS = 6 * 60 * 60
OWNER_FILENAME = "pending-manual-task-owner.json"
_ALLOWED_SOURCES = {"manual_dispatch", "recovery", "legacy_migration"}


def pending_task_owner_path(state_directory: Path) -> Path:
    return state_directory / OWNER_FILENAME


def task_digest(task: str) -> str:
    """Hash canonical LF text so Python and PowerShell agree on Windows files."""
    canonical = task.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_owner_record(record: Any, task: str) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise RuntimeError("Pending task owner metadata must be a JSON object.")
    integer_fields = ("owner_attempt", "submitted_attempt", "claim_count")
    timestamp_fields = ("created_at", "claimed_at")
    if (
        isinstance(record.get("schema_version"), bool)
        or not isinstance(record.get("schema_version"), int)
        or record.get("schema_version") != SCHEMA_VERSION
        or any(not isinstance(record.get(key), str) or not record[key] for key in (
            "task_sha256", "owner_run_id", "submitted_run_id", "source"
        ))
        or not re.fullmatch(r"[0-9a-f]{64}", str(record.get("task_sha256", "")))
        or any(
            isinstance(record.get(key), bool)
            or not isinstance(record.get(key), int)
            or record[key] < 1
            for key in integer_fields
        )
        or any(
            isinstance(record.get(key), bool)
            or not isinstance(record.get(key), (int, float))
            or not math.isfinite(float(record[key]))
            or record[key] <= 0
            for key in timestamp_fields
        )
        or record["source"] not in _ALLOWED_SOURCES
        or any(
            key in record and (
                not isinstance(record[key], str)
                or not re.fullmatch(r"[a-f0-9]{32}", record[key])
            )
            for key in ("correlation_id", "submitted_correlation_id")
        )
    ):
        raise RuntimeError(
            "Pending task owner metadata violates schema v1; preserving it."
        )
    if record["task_sha256"] != task_digest(task):
        raise RuntimeError(
            "Pending task owner digest does not match task content; preserving both records."
        )
    return record


def claim_pending_task_owner_unlocked(
    state_directory: Path,
    task: str,
    run_id: str,
    run_attempt: int,
    *,
    source: str,
) -> dict[str, Any]:
    """Claim a durable task while the caller holds the shared durable-state lock.

    The caller must first prove no other autonomous run is active. The task bytes
    are not changed; only the explicit execution owner/attempt lease is advanced.
    """
    if not isinstance(task, str) or not task.strip() or len(task) > 2000 or "\0" in task:
        raise ValueError("Pending manual task is empty or violates the 2,000-character/NUL contract.")
    if not isinstance(run_id, str) or not run_id.strip() or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", run_id):
        raise ValueError("A valid workflow run ID is required to claim a pending task.")
    if isinstance(run_attempt, bool) or not isinstance(run_attempt, int) or run_attempt < 1:
        raise ValueError("A positive workflow run attempt is required to claim a pending task.")
    if source not in _ALLOWED_SOURCES:
        raise ValueError("Unsupported pending task ownership source.")

    state_directory.mkdir(parents=True, exist_ok=True)
    owner_path = pending_task_owner_path(state_directory)
    correlation_id = os.getenv("AUTONOMOUS_ENGINEERING_CORRELATION_ID", "").strip().lower()
    if correlation_id and not re.fullmatch(r"[a-f0-9]{32}", correlation_id):
        raise ValueError("The workflow correlation ID must be 32 lowercase hexadecimal characters.")
    now = time.time()
    try:
        existing = json.loads(owner_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        existing = None
    except (OSError, ValueError) as exc:
        raise RuntimeError("Pending task owner metadata is unreadable; preserving the task.") from exc

    if existing is None:
        record: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "task_sha256": task_digest(task),
            "submitted_run_id": run_id,
            "submitted_attempt": run_attempt,
            "owner_run_id": run_id,
            "owner_attempt": run_attempt,
            "created_at": now,
            "claimed_at": now,
            "claim_count": 1,
            "source": source,
            **({"correlation_id": correlation_id, "submitted_correlation_id": correlation_id} if correlation_id else {}),
        }
    else:
        record = validate_owner_record(existing, task)
        if correlation_id:
            record = {
                **record,
                "correlation_id": correlation_id,
                "submitted_correlation_id": record.get("submitted_correlation_id") or correlation_id,
            }
        if record["owner_run_id"] != run_id or record["owner_attempt"] != run_attempt:
            record = {
                **record,
                "owner_run_id": run_id,
                "owner_attempt": run_attempt,
                "claimed_at": now,
                "claim_count": record["claim_count"] + 1,
            }

    validate_owner_record(record, task)
    temporary = owner_path.with_name(owner_path.name + f".{os.getpid()}.tmp")
    try:
        temporary.write_text(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary.replace(owner_path)
    finally:
        temporary.unlink(missing_ok=True)
    return record



def reconcile_pending_task_owner_unlocked(
    state_directory: Path,
    task: str,
    run_id: str,
    run_attempt: int,
    *,
    source: str,
) -> dict[str, Any]:
    """Reconcile stale ownership metadata without changing the durable task.

    The caller must hold the shared state lock and prove that no other run is
    active. Malformed or unsupported owner metadata is preserved under a
    unique quarantine filename. A valid digest mismatch is treated as task
    mutation and fails closed rather than transferring ownership.
    """
    owner_path = pending_task_owner_path(state_directory)
    try:
        raw = owner_path.read_bytes()
    except FileNotFoundError:
        return claim_pending_task_owner_unlocked(
            state_directory, task, run_id, run_attempt, source=source,
        )
    except OSError as exc:
        raise RuntimeError("Pending task owner metadata is unreadable; preserving the task.") from exc

    try:
        existing = json.loads(raw.decode("utf-8"))
        validate_owner_record(existing, task)
    except RuntimeError as exc:
        if "digest does not match task content" in str(exc):
            raise
        stamp = f"{run_id}-{run_attempt}-{time.time_ns()}"
    except (UnicodeDecodeError, ValueError):
        stamp = f"{run_id}-{run_attempt}-{time.time_ns()}"
    else:
        return claim_pending_task_owner_unlocked(
            state_directory, task, run_id, run_attempt, source=source,
        )

    backup_path = owner_path.with_name(f"{owner_path.name}.quarantine-{stamp}.json")
    try:
        owner_path.replace(backup_path)
    except OSError as exc:
        raise RuntimeError(
            "Stale task ownership metadata could not be quarantined; preserving the task."
        ) from exc
    try:
        return claim_pending_task_owner_unlocked(
            state_directory, task, run_id, run_attempt, source="recovery",
        )
    except Exception:
        # Restore the old record if the replacement could not be committed.
        if not owner_path.exists() and backup_path.exists():
            backup_path.replace(owner_path)
        raise


def validate_pending_task_owner_unlocked(
    state_directory: Path,
    task: str,
    run_id: str,
    run_attempt: int,
) -> dict[str, Any]:
    """Validate that the current workflow run owns the exact persisted task."""
    owner_path = pending_task_owner_path(state_directory)
    try:
        record = json.loads(owner_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("Pending task owner metadata is missing or unreadable.") from exc
    validated = validate_owner_record(record, task)
    if validated["owner_run_id"] != run_id or validated["owner_attempt"] != run_attempt:
        raise RuntimeError("The current workflow run does not own the persisted manual task.")
    elapsed = time.time() - validated["claimed_at"]
    if not 0 <= elapsed < WORKFLOW_LEASE_SECONDS:
        raise RuntimeError("The persisted task claim is outside its workflow lease; a new run must reclaim it.")
    return validated



def pending_task_claim_fingerprint_unlocked(
    state_directory: Path, run_id: str, run_attempt: int,
) -> str:
    """Capture current ownership under the caller's durable-state lock."""
    task_path = state_directory / "pending-manual-task.txt"
    owner_path = pending_task_owner_path(state_directory)
    if task_path.is_symlink() or owner_path.is_symlink():
        raise RuntimeError("Pending task or owner metadata is a symbolic link.")
    try:
        with task_path.open("rb") as stream:
            data = stream.read(8001)
    except FileNotFoundError:
        if owner_path.exists():
            raise RuntimeError("Pending task owner metadata exists without its task.")
        return "unclaimed"
    try:
        task = data.decode("utf-8")
    except UnicodeError as exc:
        raise RuntimeError("Pending task is not valid UTF-8.") from exc
    if len(data) > 8000 or not task.strip() or len(task) > 2000 or "\0" in task:
        raise RuntimeError("Pending task violates the durable text contract.")
    record = validate_pending_task_owner_unlocked(state_directory, task, run_id, run_attempt)
    fields = (
        "task_sha256", "submitted_run_id", "submitted_attempt", "created_at",
        "owner_run_id", "owner_attempt", "claim_count",
    )
    identity = json.dumps([record[key] for key in fields], separators=(",", ":"))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
