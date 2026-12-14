from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from app.windows_powershell import windows_powershell_candidates

from scripts.autonomous_engineering_pending_task_state import (
    claim_pending_task_owner_unlocked,
    reconcile_pending_task_owner_unlocked,
    pending_task_owner_path,
    task_digest,
    validate_pending_task_owner_unlocked,
)
from scripts.autonomous_engineering_state_lock import durable_state_lock


def test_task_owner_is_persisted_validated_and_reclaimed_idempotently(tmp_path: Path):
    task = "Fix recovery ownership"
    with durable_state_lock(tmp_path):
        first = claim_pending_task_owner_unlocked(
            tmp_path, task, "1001", 1, source="manual_dispatch",
        )
        validated = validate_pending_task_owner_unlocked(tmp_path, task, "1001", 1)
        repeated = claim_pending_task_owner_unlocked(
            tmp_path, task, "1001", 1, source="recovery",
        )

    assert validated["owner_run_id"] == "1001"
    assert repeated["claim_count"] == 1
    assert repeated["submitted_run_id"] == "1001"
    assert repeated["source"] == "manual_dispatch"
    assert first == repeated


def test_task_owner_correlation_id_survives_recovery_claim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    task = "Trace this durable task across recovery"
    correlation_id = "a" * 32
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CORRELATION_ID", correlation_id)
    with durable_state_lock(tmp_path):
        original = claim_pending_task_owner_unlocked(
            tmp_path, task, "2101", 1, source="manual_dispatch",
        )
        recovered = claim_pending_task_owner_unlocked(
            tmp_path, task, "2102", 2, source="recovery",
        )
    assert original["correlation_id"] == correlation_id
    assert original["submitted_correlation_id"] == correlation_id
    assert recovered["correlation_id"] == correlation_id
    assert recovered["submitted_correlation_id"] == correlation_id


def test_task_owner_recovery_claim_advances_owner_without_rewriting_submission(tmp_path: Path, monkeypatch):
    from types import SimpleNamespace
    from app import autonomous_engineering_task_owner

    now = 1_800_000_000.0
    monkeypatch.setattr(autonomous_engineering_task_owner, "time", SimpleNamespace(time=lambda: now))
    task = "Recover a previously interrupted run"
    with durable_state_lock(tmp_path):
        original = claim_pending_task_owner_unlocked(
            tmp_path, task, "2001", 1, source="manual_dispatch",
        )
        now += 1
        recovered = claim_pending_task_owner_unlocked(
            tmp_path, task, "2002", 2, source="recovery",
        )
        validated = validate_pending_task_owner_unlocked(tmp_path, task, "2002", 2)

    assert recovered["submitted_run_id"] == original["submitted_run_id"] == "2001"
    assert recovered["owner_run_id"] == validated["owner_run_id"] == "2002"
    assert recovered["owner_attempt"] == 2
    assert recovered["claim_count"] == 2
    assert recovered["lease_epoch"] == original["lease_epoch"] + 1 == 2
    assert recovered["lease_expires_at"] > original["lease_expires_at"]
    assert recovered["created_at"] == original["created_at"]
    assert recovered["claimed_at"] >= original["claimed_at"]


def test_task_owner_rejects_task_mutation_and_preserves_owner_file(tmp_path: Path):
    with durable_state_lock(tmp_path):
        claim_pending_task_owner_unlocked(
            tmp_path, "Original task", "3001", 1, source="manual_dispatch",
        )
        owner_path = pending_task_owner_path(tmp_path)
        before = owner_path.read_bytes()

        with pytest.raises(RuntimeError, match="does not match task content"):
            claim_pending_task_owner_unlocked(
                tmp_path, "Changed task", "3002", 1, source="recovery",
            )

        assert owner_path.read_bytes() == before


def test_task_owner_rejects_corrupt_or_unsupported_records(tmp_path: Path):
    owner_path = pending_task_owner_path(tmp_path)
    owner_path.parent.mkdir(parents=True, exist_ok=True)
    owner_path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")

    with durable_state_lock(tmp_path):
        with pytest.raises(RuntimeError, match="schema v1"):
            claim_pending_task_owner_unlocked(
                tmp_path, "Task", "4001", 1, source="recovery",
            )


def test_task_owner_requires_valid_run_identity_and_attempt(tmp_path: Path):
    with pytest.raises(ValueError, match="run ID"):
        claim_pending_task_owner_unlocked(
            tmp_path, "Task", "../invalid", 1, source="recovery",
        )
    with pytest.raises(ValueError, match="attempt"):
        claim_pending_task_owner_unlocked(
            tmp_path, "Task", "4002", 0, source="recovery",
        )


def test_task_digest_normalizes_all_supported_newline_styles():
    assert task_digest("first line\nsecond line") == task_digest("first line\r\nsecond line")
    assert task_digest("first line\nsecond line") == task_digest("first line\rsecond line")


def test_owner_record_is_portable_between_windows_and_unix_newlines(tmp_path: Path):
    with durable_state_lock(tmp_path):
        original = claim_pending_task_owner_unlocked(
            tmp_path, "first line\nsecond line", "4501", 1, source="manual_dispatch",
        )
        validated = validate_pending_task_owner_unlocked(
            tmp_path, "first line\r\nsecond line", "4501", 1,
        )

    assert validated == original
    assert validated["task_sha256"] == task_digest("first line\rsecond line")


@pytest.mark.skipif(os.name != "nt", reason="PowerShell/.NET SHA-256 interoperability is Windows-only")
@pytest.mark.parametrize(
    "task",
    [
        "Repair checkpoint ownership — خطای بازیابی",
        "first line\nsecond line",
        "first line\r\nsecond line",
        "first line\rsecond line",
        "first line\r\nsecond line\nthird line\rfourth line",
    ],
)
def test_powershell_and_python_compute_identical_task_digest(task: str):
    module_path = Path(__file__).resolve().parents[1] / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "AutonomousEngineeringTaskState.psm1"
    escaped = task.replace("`", "``").replace('"', '`"').replace("\r", "`r").replace("\n", "`n")
    script = (
        f"Import-Module '{module_path}'; "
        f'$task = "{escaped}"; '
        "Get-AutonomousTaskDigest -Task $task"
    )
    result = subprocess.run(
        [windows_powershell_candidates()[0], "-NoProfile", "-Command", script],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    assert result.stdout.strip() == task_digest(task)



def test_legacy_v1_owner_is_upgraded_without_extending_its_lease(tmp_path, monkeypatch):
    from app import autonomous_engineering_task_owner as owner

    task = "Migrate legacy fencing metadata"
    now = 2000.0
    monkeypatch.setattr(owner.time, "time", lambda: now)
    with durable_state_lock(tmp_path):
        legacy = claim_pending_task_owner_unlocked(
            tmp_path, task, "5100", 1, source="manual_dispatch",
        )
        legacy.pop("lease_epoch")
        legacy.pop("lease_expires_at")
        legacy["schema_version"] = 1
        legacy_expiry = legacy["claimed_at"] + owner.WORKFLOW_LEASE_SECONDS
        owner_path = pending_task_owner_path(tmp_path)
        owner_path.write_text(json.dumps(legacy), encoding="utf-8")

        upgraded = claim_pending_task_owner_unlocked(
            tmp_path, task, "5100", 1, source="recovery",
        )

    assert upgraded["schema_version"] == 2
    assert upgraded["lease_epoch"] == legacy["claim_count"]
    assert upgraded["lease_expires_at"] == legacy_expiry
    assert upgraded["claimed_at"] == legacy["claimed_at"]
    assert upgraded["claim_count"] == legacy["claim_count"]


def test_owner_validation_rejects_a_stale_explicit_epoch(tmp_path):
    task = "Reject stale fencing token"
    with durable_state_lock(tmp_path):
        record = claim_pending_task_owner_unlocked(
            tmp_path, task, "5200", 1, source="manual_dispatch",
        )
        with pytest.raises(RuntimeError, match="fencing epoch is stale"):
            validate_pending_task_owner_unlocked(
                tmp_path, task, "5200", 1,
                expected_lease_epoch=record["lease_epoch"] + 1,
            )


def test_owner_v2_requires_epoch_to_match_claim_generation(tmp_path):
    from app.autonomous_engineering_task_owner import validate_owner_record

    task = "Validate monotonic epoch contract"
    with durable_state_lock(tmp_path):
        record = claim_pending_task_owner_unlocked(
            tmp_path, task, "5300", 1, source="manual_dispatch",
        )
    invalid = {**record, "lease_epoch": record["lease_epoch"] + 1}
    with pytest.raises(RuntimeError, match="fencing epoch or expiry"):
        validate_owner_record(invalid, task)


def test_reconcile_refuses_changed_task_and_preserves_owner(tmp_path: Path):
    owner_path = pending_task_owner_path(tmp_path)
    with durable_state_lock(tmp_path):
        claim_pending_task_owner_unlocked(
            tmp_path, "Previous task", "old-run", 1, source="manual_dispatch",
        )
        previous_owner = owner_path.read_bytes()

        with pytest.raises(RuntimeError, match="does not match task content"):
            reconcile_pending_task_owner_unlocked(
                tmp_path, "Changed task", "new-run", 2, source="recovery",
            )

    assert owner_path.read_bytes() == previous_owner
    assert not list(tmp_path.glob("pending-manual-task-owner.json.quarantine-*.json"))



@pytest.mark.skipif(os.name != "nt", reason="PowerShell/.NET owner contract interoperability is Windows-only")
def test_powershell_reads_and_advances_the_explicit_owner_fencing_epoch(tmp_path: Path):
    import time

    task = "PowerShell must share the same fenced lease contract"
    now = time.time()
    record = {
        "schema_version": 2,
        "task_sha256": task_digest(task),
        "submitted_run_id": "7200",
        "submitted_attempt": 1,
        "owner_run_id": "7200",
        "owner_attempt": 1,
        "created_at": now - 1,
        "claimed_at": now - 1,
        "claim_count": 4,
        "lease_epoch": 4,
        "lease_expires_at": now + 300,
        "source": "manual_dispatch",
    }
    owner_path = pending_task_owner_path(tmp_path)
    owner_path.write_text(json.dumps(record), encoding="utf-8")
    module_path = Path(__file__).resolve().parents[1] / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "AutonomousEngineeringTaskState.psm1"
    script = f"""
$ErrorActionPreference = "Stop"
Import-Module '{module_path}' -Force
$before = Get-AutonomousTaskOwnerRecord -Path '{owner_path}' -Task '{task}'
if ($before.lease_epoch -ne 4 -or $before.lease_expires_at -ne {record["lease_expires_at"]!r}) {{
    throw "PowerShell did not read the v2 fencing epoch and exact lease deadline."
}}
Write-AutonomousTaskOwnerRecord -Path '{owner_path}' -Task '{task}' -RunId "7200" -RunAttempt 1 -Source manual_dispatch -Existing $before | Out-Null
$same = Get-AutonomousTaskOwnerRecord -Path '{owner_path}' -Task '{task}'
if ($same.schema_version -ne 2 -or $same.lease_epoch -ne 4 -or $same.lease_expires_at -ne {record["lease_expires_at"]!r}) {{
    throw "An idempotent PowerShell claim extended or changed its existing lease."
}}
Write-AutonomousTaskOwnerRecord -Path '{owner_path}' -Task '{task}' -RunId "7201" -RunAttempt 1 -Source recovery -Existing $same | Out-Null
$next = Get-AutonomousTaskOwnerRecord -Path '{owner_path}' -Task '{task}'
if ($next.schema_version -ne 2 -or $next.lease_epoch -ne 5 -or $next.claim_count -ne 5 -or $next.lease_expires_at -le {record["lease_expires_at"]!r}) {{
    throw "A new PowerShell owner did not advance the fencing epoch and deadline."
}}
"""
    result = subprocess.run(
        [windows_powershell_candidates()[0], "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    saved = json.loads(owner_path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == 2
    assert saved["lease_epoch"] == saved["claim_count"] == 5
    assert saved["owner_run_id"] == "7201"


def test_reconcile_fails_closed_on_malformed_owner_without_resetting_epoch(tmp_path: Path):
    owner_path = pending_task_owner_path(tmp_path)
    owner_path.write_text("{malformed", encoding="utf-8")

    with durable_state_lock(tmp_path):
        with pytest.raises(RuntimeError, match="cannot be safely fenced"):
            reconcile_pending_task_owner_unlocked(
                tmp_path, "Durable task", "5002", 1, source="recovery",
            )

    assert owner_path.read_text(encoding="utf-8") == "{malformed"
    assert not list(tmp_path.glob("pending-manual-task-owner.json.quarantine-*.json"))


def test_task_owner_schema_version_requires_a_json_integer(tmp_path):
    task = "Validate ownership consistently across adapters"
    with durable_state_lock(tmp_path):
        record = claim_pending_task_owner_unlocked(tmp_path, task, "1001", 1, source="manual_dispatch")
        owner_path = pending_task_owner_path(tmp_path)
        invalid = json.dumps({**record, "schema_version": 1.0})
        owner_path.write_text(invalid, encoding="utf-8")

        with pytest.raises(RuntimeError, match="violates schema v1"):
            validate_pending_task_owner_unlocked(tmp_path, task, "1001", 1)

        assert owner_path.read_text(encoding="utf-8") == invalid



def test_task_owner_epoch_recovers_after_abrupt_worker_process_exit(tmp_path: Path):
    task = "Recover the same durable task after a worker crash"
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    root = Path(__file__).resolve().parents[1]
    code = f"""
import os
from pathlib import Path
from scripts.autonomous_engineering_state_lock import durable_state_lock
from app.autonomous_engineering_task_owner import claim_pending_task_owner_unlocked
state = Path({str(tmp_path)!r})
with durable_state_lock(state):
    claim_pending_task_owner_unlocked(state, {task!r}, "7001", 1, source="manual_dispatch")
    os._exit(73)
"""
    crashed = subprocess.run(
        [os.sys.executable, "-c", code],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert crashed.returncode == 73

    persisted = json.loads(pending_task_owner_path(tmp_path).read_text(encoding="utf-8"))
    assert persisted["owner_run_id"] == "7001"
    assert persisted["lease_epoch"] == 1
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == task

    with durable_state_lock(tmp_path):
        recovered = reconcile_pending_task_owner_unlocked(
            tmp_path, task, "7002", 1, source="recovery",
        )
        assert validate_pending_task_owner_unlocked(
            tmp_path, task, "7002", 1, expected_lease_epoch=2,
        ) == recovered
        with pytest.raises(RuntimeError, match="does not own"):
            validate_pending_task_owner_unlocked(tmp_path, task, "7001", 1)

    assert recovered["lease_epoch"] == persisted["lease_epoch"] + 1
    assert recovered["claim_count"] == recovered["lease_epoch"]
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == task


def test_crash_before_owner_atomic_replace_keeps_last_committed_epoch(tmp_path: Path):
    task = "Do not promote an uncommitted ownership epoch"
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    with durable_state_lock(tmp_path):
        committed = claim_pending_task_owner_unlocked(
            tmp_path, task, "7101", 1, source="manual_dispatch",
        )

    root = Path(__file__).resolve().parents[1]
    code = f"""
import os
from pathlib import Path
from scripts.autonomous_engineering_state_lock import durable_state_lock
from app.autonomous_engineering_task_owner import claim_pending_task_owner_unlocked
original_replace = Path.replace
def crash_before_replace(self, target):
    if self.name.startswith("pending-manual-task-owner.json.") and self.name.endswith(".tmp"):
        os._exit(74)
    return original_replace(self, target)
Path.replace = crash_before_replace
state = Path({str(tmp_path)!r})
with durable_state_lock(state):
    claim_pending_task_owner_unlocked(state, {task!r}, "7102", 1, source="recovery")
"""
    crashed = subprocess.run(
        [os.sys.executable, "-c", code],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert crashed.returncode == 74
    committed_after_crash = json.loads(pending_task_owner_path(tmp_path).read_text(encoding="utf-8"))
    assert committed_after_crash["lease_epoch"] == committed["lease_epoch"]
    assert list(tmp_path.glob("pending-manual-task-owner.json.*.tmp"))

    with durable_state_lock(tmp_path):
        recovered = reconcile_pending_task_owner_unlocked(
            tmp_path, task, "7102", 1, source="recovery",
        )

    assert recovered["lease_epoch"] == committed["lease_epoch"] + 1
    assert json.loads(pending_task_owner_path(tmp_path).read_text(encoding="utf-8"))["lease_epoch"] == 2
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == task


def test_expired_worker_cannot_publish_and_new_attempt_preserves_task(tmp_path, monkeypatch):
    from app import autonomous_engineering_task_owner as owner

    task = "Continue the saved changes"
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    with durable_state_lock(tmp_path):
        now = 1000.0
        monkeypatch.setattr(owner.time, "time", lambda: now)
        original = claim_pending_task_owner_unlocked(tmp_path, task, "140", 1, source="manual_dispatch")
        old_proof = owner.pending_task_claim_fingerprint_unlocked(tmp_path, "140", 1)
        now += owner.WORKFLOW_LEASE_SECONDS
        # The same run/attempt cannot renew or rewrite an expired lease.
        with pytest.raises(RuntimeError, match="lease has expired"):
            claim_pending_task_owner_unlocked(tmp_path, task, "140", 1, source="recovery")
        with pytest.raises(RuntimeError, match="lease has expired"):
            owner.pending_task_claim_fingerprint_unlocked(tmp_path, "140", 1)
        assert owner.validate_owner_record(original, task) == original
        recovered = reconcile_pending_task_owner_unlocked(tmp_path, task, "140", 2, source="recovery")
        assert recovered["claim_count"] == original["claim_count"] + 1
        assert owner.pending_task_claim_fingerprint_unlocked(tmp_path, "140", 2) != old_proof
        assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == task
