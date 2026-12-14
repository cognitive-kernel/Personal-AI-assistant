import pytest

from engineering_module.task_owner import (
    MAX_FENCING_EPOCH, WORKFLOW_LEASE_SECONDS,
    claim_pending_task_owner_unlocked, owner_fence, task_digest, validate_owner_record,
)


def test_owner_record_claim_has_explicit_monotonic_fence(tmp_path, monkeypatch):
    now = 1_800_000_000.0
    monkeypatch.setattr("engineering_module.task_owner.time.time", lambda: now)
    task = "portable task"
    record = claim_pending_task_owner_unlocked(tmp_path, task, "run-1", 1, source="manual_dispatch")
    assert record["lease_epoch"] == 1
    assert record["claim_count"] == 1
    assert record["lease_expires_at"] == now + WORKFLOW_LEASE_SECONDS
    assert owner_fence(record)["task_sha256"] == task_digest(task)


def test_owner_record_rejects_mismatched_task_digest():
    task = "expected"
    record = {
        "schema_version": 2, "task_sha256": task_digest(task),
        "submitted_run_id": "run-1", "submitted_attempt": 1,
        "owner_run_id": "run-1", "owner_attempt": 1,
        "created_at": 1_800_000_000.0, "claimed_at": 1_800_000_000.0,
        "claim_count": 1, "lease_epoch": 1,
        "lease_expires_at": 1_800_000_000.0 + WORKFLOW_LEASE_SECONDS,
        "source": "manual_dispatch",
    }
    with pytest.raises(RuntimeError, match="digest does not match"):
        validate_owner_record(record, "different")


def test_fencing_epoch_limit_is_explicit():
    assert MAX_FENCING_EPOCH == (1 << 63) - 1
