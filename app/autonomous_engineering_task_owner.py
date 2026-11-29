from __future__ import annotations

import hashlib
import json
import math
import os
import re
import time
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 2
LEGACY_SCHEMA_VERSION = 1
# Manual controller workflows have a hard six-hour upper bound. Persist the
# absolute deadline so every language/runtime enforces the same lease.
WORKFLOW_LEASE_SECONDS = 6 * 60 * 60
MAX_FENCING_EPOCH = (1 << 63) - 1
OWNER_FILENAME = "pending-manual-task-owner.json"
_ALLOWED_SOURCES = {"manual_dispatch", "recovery", "legacy_migration"}
_INTEGER_FIELDS = ("owner_attempt", "submitted_attempt", "claim_count")


def pending_task_owner_path(state_directory: Path) -> Path:
    return state_directory / OWNER_FILENAME


def task_digest(task: str) -> str:
    """Hash canonical LF text so Python, PowerShell, C# and POSIX agree."""
    canonical = task.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_owner_record(record: Any, task: str) -> dict[str, Any]:
    """Validate v1/v2 metadata and return a normalized record with an explicit fence.

    Schema v1 is read-only compatible: its epoch is derived from claim_count and
    its deadline from claimed_at. The caller may upgrade it only while holding
    the shared durable-state lock. Reads never rewrite persisted bytes.
    """
    if not isinstance(record, dict):
        raise RuntimeError("Pending task owner metadata must be a JSON object.")
    schema = record.get("schema_version")
    if (
        isinstance(schema, bool)
        or not isinstance(schema, int)
        or schema not in {LEGACY_SCHEMA_VERSION, SCHEMA_VERSION}
        or any(not isinstance(record.get(key), str) or not record[key] for key in (
            "task_sha256", "owner_run_id", "submitted_run_id", "source"
        ))
        or not re.fullmatch(r"[0-9a-f]{64}", str(record.get("task_sha256", "")))
        or any(
            isinstance(record.get(key), bool)
            or not isinstance(record.get(key), int)
            or record[key] < 1
            or (key == "claim_count" and record[key] > MAX_FENCING_EPOCH)
            for key in _INTEGER_FIELDS
        )
        or any(
            isinstance(record.get(key), bool)
            or not isinstance(record.get(key), (int, float))
            or not math.isfinite(float(record[key]))
            or record[key] <= 0
            for key in ("created_at", "claimed_at")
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
            "Pending task owner metadata violates schema v1/v2 or has an unsupported schema; preserving it."
        )

    if schema == LEGACY_SCHEMA_VERSION:
        # Historical claim_count already advanced once per owner generation.
        # Derive—not renew—the old lease deadline during compatibility reads.
        lease_epoch = record["claim_count"]
        lease_expires_at = float(record["claimed_at"]) + WORKFLOW_LEASE_SECONDS
    else:
        lease_epoch = record.get("lease_epoch")
        lease_expires_at = record.get("lease_expires_at")
        if (
            isinstance(lease_epoch, bool)
            or not isinstance(lease_epoch, int)
            or lease_epoch < 1
            or lease_epoch > MAX_FENCING_EPOCH
            or lease_epoch != record["claim_count"]
            or isinstance(lease_expires_at, bool)
            or not isinstance(lease_expires_at, (int, float))
            or not math.isfinite(float(lease_expires_at))
        ):
            raise RuntimeError("Pending task owner fencing epoch or expiry violates schema v2; preserving it.")
        lease_expires_at = float(lease_expires_at)

    claimed_at = float(record["claimed_at"])
    # Permit an explicitly revoked/expired lease (deadline at/before now), but
    # never a deadline later than the original six-hour maximum.
    if (
        lease_expires_at < claimed_at
        or lease_expires_at > claimed_at + WORKFLOW_LEASE_SECONDS + 1.0
    ):
        raise RuntimeError("Pending task owner expiry is outside its permitted lease window; preserving it.")

    if record["task_sha256"] != task_digest(task):
        raise RuntimeError(
            "Pending task owner digest does not match task content; preserving both records."
        )

    normalized = dict(record)
    normalized["lease_epoch"] = lease_epoch
    normalized["lease_expires_at"] = lease_expires_at
    return normalized


def owner_fence(record: dict[str, Any]) -> dict[str, Any]:
    """Return the portable identity that downstream mutations must revalidate."""
    return {
        "task_sha256": record["task_sha256"],
        "created_at": float(record["created_at"]),
        "owner_run_id": record["owner_run_id"],
        "owner_attempt": record["owner_attempt"],
        "lease_epoch": record["lease_epoch"],
        "lease_expires_at": record["lease_expires_at"],
    }


def claim_pending_task_owner_unlocked(
    state_directory: Path,
    task: str,
    run_id: str,
    run_attempt: int,
    *,
    source: str,
) -> dict[str, Any]:
    """Claim a durable task while the caller holds the shared durable-state lock.

    The caller must first prove no other autonomous run is active. A transfer
    increments the monotonic epoch and starts a new lease. Replaying the same
    run/attempt is idempotent and never extends an existing deadline.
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
            "lease_epoch": 1,
            "lease_expires_at": now + WORKFLOW_LEASE_SECONDS,
            "source": source,
            **({"correlation_id": correlation_id, "submitted_correlation_id": correlation_id} if correlation_id else {}),
        }
    else:
        record = validate_owner_record(existing, task)
        if correlation_id:
            record["correlation_id"] = correlation_id
            record["submitted_correlation_id"] = (
                record.get("submitted_correlation_id") or correlation_id
            )
        if record["owner_run_id"] != run_id or record["owner_attempt"] != run_attempt:
            if record["lease_epoch"] >= MAX_FENCING_EPOCH:
                raise RuntimeError("Pending task fencing epoch is exhausted; refusing to wrap or reset it.")
            next_epoch = record["lease_epoch"] + 1
            record.update({
                "schema_version": SCHEMA_VERSION,
                "owner_run_id": run_id,
                "owner_attempt": run_attempt,
                "claimed_at": now,
                "claim_count": next_epoch,
                "lease_epoch": next_epoch,
                "lease_expires_at": now + WORKFLOW_LEASE_SECONDS,
            })
        else:
            if now < float(record["claimed_at"]) or now >= record["lease_expires_at"]:
                raise RuntimeError("The current task lease has expired; this workflow attempt cannot renew it.")
            # Upgrade a legacy record without changing its original expiry.
            record["schema_version"] = SCHEMA_VERSION
            record["lease_epoch"] = record["lease_epoch"]
            record["lease_expires_at"] = record["lease_expires_at"]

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
        # A changed task is a distinct integrity violation and must remain
        # visible to callers instead of being collapsed into a schema error.
        if "digest does not match task content" in str(exc):
            raise
        # Never reset a fencing counter after corrupt/unsupported metadata:
        # an old worker may still hold the previous epoch.
        raise RuntimeError(
            "Pending task owner metadata cannot be safely fenced; preserving it for recovery."
        ) from exc
    except (UnicodeDecodeError, ValueError) as exc:
        raise RuntimeError(
            "Pending task owner metadata cannot be safely fenced because it is malformed; preserving it."
        ) from exc
    return claim_pending_task_owner_unlocked(
        state_directory, task, run_id, run_attempt, source=source,
    )


def validate_pending_task_owner_unlocked(
    state_directory: Path,
    task: str,
    run_id: str,
    run_attempt: int,
    *,
    expected_lease_epoch: int | None = None,
) -> dict[str, Any]:
    """Validate the owner, explicit fencing epoch, and unexpired lease."""
    owner_path = pending_task_owner_path(state_directory)
    try:
        record = json.loads(owner_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("Pending task owner metadata is missing or unreadable.") from exc
    validated = validate_owner_record(record, task)
    if validated["owner_run_id"] != run_id or validated["owner_attempt"] != run_attempt:
        raise RuntimeError("The current workflow run does not own the persisted manual task.")
    if expected_lease_epoch is not None and (
        isinstance(expected_lease_epoch, bool)
        or not isinstance(expected_lease_epoch, int)
        or expected_lease_epoch != validated["lease_epoch"]
    ):
        raise RuntimeError("The pending task fencing epoch is stale.")
    now = time.time()
    if now < float(validated["claimed_at"]) or now >= validated["lease_expires_at"]:
        raise RuntimeError("The persisted task lease has expired; a new run must reclaim it.")
    return validated


def pending_task_claim_fingerprint_unlocked(
    state_directory: Path, run_id: str, run_attempt: int,
) -> str:
    """Capture the current owner/epoch/expiry fence under the durable-state lock."""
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
        "owner_run_id", "owner_attempt", "claim_count", "lease_epoch", "lease_expires_at",
    )
    identity = json.dumps([record[key] for key in fields], separators=(",", ":"))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
