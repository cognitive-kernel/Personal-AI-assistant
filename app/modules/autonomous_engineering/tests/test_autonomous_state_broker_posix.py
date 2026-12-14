from __future__ import annotations

import json
import os
import socket
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "scripts" / "autonomous_state_broker_service_posix.py"


@contextmanager
def _run_posix_broker(state_dir, socket_path, *, service=SERVICE, client_uid=None, cwd=ROOT):
    command = [
        sys.executable,
        "-I",
        "-S",
        str(service),
        "--state-dir",
        str(state_dir),
        "--socket-path",
        str(socket_path),
    ]
    if client_uid is not None:
        command.extend(("--client-uid", str(client_uid)))
    process = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if process.poll() is not None:
                stdout, stderr = process.communicate(timeout=2)
                pytest.fail(f"POSIX state broker exited during startup: {stdout}\n{stderr}")
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as probe:
                try:
                    probe.connect(str(socket_path))
                except (FileNotFoundError, ConnectionRefusedError):
                    time.sleep(0.025)
                    continue
            break
        else:
            pytest.fail("POSIX state broker did not start listening before the deadline.")

        yield
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@pytest.fixture
def posix_broker(monkeypatch, tmp_path):
    if os.name == "nt" or not hasattr(socket, "AF_UNIX"):
        pytest.skip("POSIX Unix-domain sockets are not available on this platform.")

    from engineering_module.infrastructure import state_broker_config as config
    from engineering_module.infrastructure import state_broker as broker

    state_dir = tmp_path / "state"
    state_dir.mkdir(mode=0o700)
    socket_dir = tmp_path / "broker-socket"
    socket_dir.mkdir(mode=0o755)
    socket_dir.chmod(0o755)
    socket_path = socket_dir / "broker.sock"

    config_value = {
        "schema_version": 1,
        "state_directory": str(state_dir),
        "socket_path": str(socket_path),
        "service_uid": os.geteuid(),
    }
    # The integration test runs without root privileges. Exercise the actual
    # Unix socket client while replacing only the already-validated machine
    # configuration reader; production config ownership checks stay strict.
    monkeypatch.setattr(config, "load_config", lambda missing_ok=True: config_value)

    with _run_posix_broker(state_dir, socket_path):
        yield state_dir, socket_path, broker


def test_posix_broker_health_and_progress_use_one_shared_socket(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    current = {
        "run_id": "123",
        "status": "running",
        "phase_label": "تست",
        "activity": "اجرای تست Broker",
        "percent": 37,
        "updated_at": "2026-11-18T00:00:00Z",
    }
    (state_dir / "current.json").write_text(json.dumps(current), encoding="utf-8")
    (state_dir / "history.jsonl").write_text(
        json.dumps({"type": "project_snapshot", "date": "2026-11-18", "engineering_percent": 30}) + "\n",
        encoding="utf-8",
    )
    (state_dir / "events.jsonl").write_text(
        json.dumps({
            "type": "progress_event",
            "updated_at": current["updated_at"],
            "phase_label": "تست",
            "activity": "اجرای تست Broker",
            "percent": 37,
            "status": "running",
            "secret": "must-not-leak",
        }) + "\n",
        encoding="utf-8",
    )

    assert broker.health() is True
    snapshot = broker.progress()
    assert snapshot["current"] == current
    assert snapshot["history"][0]["date"] == "2026-11-18"
    assert snapshot["events"] == [{
        "updated_at": current["updated_at"],
        "phase_label": "تست",
        "activity": "اجرای تست Broker",
        "percent": 37,
        "status": "running",
    }]
    assert "secret" not in repr(snapshot)



def test_posix_broker_pending_work_and_cleanup_preserve_durable_state(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    (state_dir / "pending-manual-task.txt").write_text("private task", encoding="utf-8")
    (state_dir / "pending-autonomous-pr.json").write_text('{"number":123}', encoding="utf-8")
    (state_dir / "current.json").write_text('{"status":"running"}', encoding="utf-8")
    (state_dir / "events.jsonl").write_text('{"type":"progress_event"}\n', encoding="utf-8")
    (state_dir / "history.jsonl").write_text('{"type":"project_snapshot"}\n', encoding="utf-8")
    (state_dir / "scorecard-baseline.json").write_text('{"date":"2026-11-18"}', encoding="utf-8")

    pending = broker.pending_work()
    assert pending["available"] is True
    assert pending["blocked"] is True
    assert pending["markers"]["pending_task"] is True
    assert pending["markers"]["pending_pr"] is True
    assert "private task" not in repr(pending)

    with pytest.raises(broker.StateBrokerConflict, match="Durable task state is pending") as conflict:
        broker.cleanup()
    assert any("pending-manual-task.txt" in item for item in conflict.value.blockers)
    assert any("pending-autonomous-pr.json" in item for item in conflict.value.blockers)
    assert (state_dir / "current.json").exists()
    assert (state_dir / "events.jsonl").exists()

    (state_dir / "pending-manual-task.txt").unlink()
    (state_dir / "pending-autonomous-pr.json").unlink()
    cleaned = broker.cleanup()
    assert cleaned["conflict"] is False
    assert cleaned["cleaned"] is True
    assert (state_dir / "current.json").read_text(encoding="utf-8") == '{"status":"running"}'
    assert (state_dir / "events.jsonl").read_text(encoding="utf-8") == '{"type":"progress_event"}\n'
    assert {"current.json", "events.jsonl"} <= set(cleaned["preserved"])
    assert (state_dir / "history.jsonl").exists()
    assert (state_dir / "scorecard-baseline.json").exists()

def test_posix_broker_diagnostics_are_run_scoped_and_bounded(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    directory = state_dir / "run-diagnostics"
    directory.mkdir()
    payload = {
        "schema_version": 1,
        "run_id": "4321",
        "updated_at": "2026-11-18T00:00:00Z",
        "diagnostics": [{
            "stage": "test",
            "summary": "safe summary",
            "detail": "x" * 20_000,
            "task": 4,
            "attempt": 2,
            "private_key": "must-not-leak",
        }],
    }
    (directory / "4321.json").write_text(json.dumps(payload), encoding="utf-8")

    result = broker.diagnostics(4321)
    assert result is not None
    assert result["run_id"] == "4321"
    assert len(result["diagnostics"][0]["detail"]) == 12_000
    assert "private_key" not in repr(result)
    assert broker.diagnostics(9876) is None


def test_posix_broker_rejects_non_allowlisted_endpoints_without_socket_access(posix_broker):
    _state_dir, _socket_path, broker = posix_broker

    with pytest.raises(ValueError, match="Unsupported state-broker endpoint"):
        broker.request("GET", "/v1/files?path=/etc/passwd")



def _write_posix_checkpoint_fixture(state_dir: Path, run_id: str = "run-123"):
    patch = b"private checkpoint patch bytes"
    stem = f"worktree-checkpoint-{run_id}-1"
    (state_dir / f"{stem}.patch").write_bytes(patch)
    metadata = {
        "schema_version": 4,
        "run_id": run_id,
        "task": 1,
        "base_sha": "e" * 40,
        "updated_at": 1763452800.25,
        "patch_bytes": len(patch),
        "watcher_pid": None,
        "watcher_started_at": None,
        "watcher_ready": False,
    }
    (state_dir / f"{stem}.json").write_text(json.dumps(metadata), encoding="utf-8")
    index = {
        "schema_version": 1,
        "active": True,
        "run_id": run_id,
        "task": 1,
        "base_sha": metadata["base_sha"],
        "updated_at": metadata["updated_at"],
        "patch_bytes": len(patch),
        "plan_available": False,
    }
    index_path = state_dir / "latest-worktree-checkpoint.json"
    index_path.write_text(json.dumps(index), encoding="utf-8")
    return stem, index_path, patch


def test_posix_broker_exposes_only_verified_checkpoint_summary_and_blocks_cleanup(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    stem, index_path, patch = _write_posix_checkpoint_fixture(state_dir)

    pending = broker.pending_work()
    assert pending["available"] is True
    assert pending["blocked"] is True
    assert pending["checkpoint"]["available"] is True
    assert pending["checkpoint"]["verified"] is True
    assert pending["checkpoint"]["run_id"] == "run-123"
    assert pending["checkpoint"]["task"] == 1
    assert pending["checkpoint"]["patch_bytes"] == len(patch)
    assert patch.decode() not in repr(pending)
    assert str(state_dir) not in repr(pending)
    assert "path" not in pending["checkpoint"]

    with pytest.raises(broker.StateBrokerConflict, match="Durable task state is pending"):
        broker.cleanup()
    assert (state_dir / f"{stem}.patch").read_bytes() == patch
    assert (state_dir / f"{stem}.json").is_file()

    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["active"] = False
    index_path.write_text(json.dumps(index), encoding="utf-8")

    empty = broker.pending_work()
    assert empty["available"] is True
    assert empty["blocked"] is False
    assert empty["checkpoint"] == {"available": False, "verified": True}

    cleaned = broker.cleanup()
    assert cleaned["conflict"] is False
    assert cleaned["cleaned"] is True
    assert (state_dir / f"{stem}.patch").read_bytes() == patch
    assert (state_dir / f"{stem}.json").is_file()


def test_posix_broker_fails_closed_on_checkpoint_pointer_mismatch(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    stem, index_path, _patch = _write_posix_checkpoint_fixture(state_dir)
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["patch_bytes"] += 1
    index_path.write_text(json.dumps(index), encoding="utf-8")

    pending = broker.pending_work()
    assert pending["available"] is True
    assert pending["blocked"] is True
    assert pending["checkpoint"]["available"] is True
    assert pending["checkpoint"]["verified"] is False
    with pytest.raises(broker.StateBrokerConflict, match="Durable task state is pending"):
        broker.cleanup()
    assert (state_dir / f"{stem}.patch").is_file()
    assert (state_dir / f"{stem}.json").is_file()



def test_posix_broker_cleanup_refuses_while_checkpoint_watcher_owns_lock(posix_broker):
    import fcntl

    state_dir, _socket_path, broker = posix_broker
    lock_path = state_dir / "autonomous-checkpoint-store.lock"
    with lock_path.open("a+b") as handle:
        handle.seek(0, os.SEEK_END)
        if handle.tell() == 0:
            handle.write(b"\0")
            handle.flush()
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            with pytest.raises(broker.StateBrokerConflict) as conflict:
                broker.cleanup()
            assert "checkpoint_writer_active" in conflict.value.blockers
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)



def test_posix_broker_resolves_legacy_checkpoint_from_current_run_without_index(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    stem, index_path, patch = _write_posix_checkpoint_fixture(state_dir, "run-legacy")
    index_path.unlink()
    (state_dir / "current.json").write_text(
        json.dumps({"run_id": "run-legacy", "status": "completed"}),
        encoding="utf-8",
    )

    pending = broker.pending_work()
    assert pending["blocked"] is True
    assert pending["checkpoint"]["available"] is True
    assert pending["checkpoint"]["verified"] is True
    assert pending["checkpoint"]["run_id"] == "run-legacy"
    assert pending["checkpoint"]["patch_bytes"] == len(patch)
    with pytest.raises(broker.StateBrokerConflict):
        broker.cleanup()
    assert (state_dir / f"{stem}.patch").is_file()



def test_posix_broker_does_not_misclassify_completed_current_run_without_checkpoint(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    (state_dir / "current.json").write_text(
        json.dumps({"run_id": "run-already-completed", "status": "completed"}),
        encoding="utf-8",
    )

    pending = broker.pending_work()
    assert pending["available"] is True
    assert pending["blocked"] is False
    assert pending["checkpoint"] == {"available": False, "verified": True}



def test_posix_broker_reports_empty_checkpoint_when_current_progress_is_absent(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    assert not (state_dir / "current.json").exists()
    assert not (state_dir / "latest-worktree-checkpoint.json").exists()

    pending = broker.pending_work()
    assert pending["available"] is True
    assert pending["blocked"] is False
    assert pending["checkpoint"] == {"available": False, "verified": True}


def _write_pending_task_fixture(state_dir: Path, task: str = "preserve this task"):
    import hashlib

    task_bytes = task.encode("utf-8")
    (state_dir / "pending-manual-task.txt").write_bytes(task_bytes)
    owner = {
        "schema_version": 2,
        "task_sha256": hashlib.sha256(task_bytes).hexdigest(),
        "submitted_run_id": "12345",
        "submitted_attempt": 1,
        "owner_run_id": "12345",
        "owner_attempt": 1,
        "created_at": 1763500000.0,
        "claimed_at": 1763500000.0,
        "claim_count": 1,
        "lease_epoch": 1,
        "lease_expires_at": 1763521600.0,
        "source": "manual_dispatch",
    }
    owner_raw = json.dumps(owner, sort_keys=True).encode("utf-8")
    (state_dir / "pending-manual-task-owner.json").write_bytes(owner_raw)


def test_posix_broker_fails_closed_when_owner_metadata_has_no_task(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    (state_dir / "pending-manual-task-owner.json").write_text("{}", encoding="utf-8")

    with pytest.raises(broker.StateBrokerConflict) as conflict:
        broker.request("GET", "/v1/tasks/pending")
    assert "owner_metadata_without_task" in conflict.value.blockers
    assert (state_dir / "pending-manual-task-owner.json").exists()


def test_posix_broker_pending_task_archive_restore_preserves_bytes(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    _write_pending_task_fixture(state_dir)
    task_bytes = (state_dir / "pending-manual-task.txt").read_bytes()
    owner_bytes = (state_dir / "pending-manual-task-owner.json").read_bytes()

    pending = broker.request("GET", "/v1/tasks/pending")
    assert pending["available"] is True
    assert len(pending["tasks"]) == 1
    item = pending["tasks"][0]
    assert item["status"] == "pending"
    assert "preserve this task" not in repr(pending)
    assert str(state_dir) not in repr(pending)

    archived = broker.request(
        "POST", "/v1/tasks/archive",
        body={"task_id": item["task_id"], "revision": item["revision"]},
    )
    assert archived == {"task_id": item["task_id"], "status": "archived", "preserved": True}
    assert not (state_dir / "pending-manual-task.txt").exists()
    assert not (state_dir / "pending-manual-task-owner.json").exists()

    archive_listing = broker.request("GET", "/v1/tasks/archived")
    saved = archive_listing["tasks"][0]
    assert saved["task_id"] == item["task_id"]
    assert saved["status"] == "archived"
    assert saved["source"] == "manual_dispatch"
    package = state_dir / "archived-pending-tasks" / item["task_id"]
    assert (package / "task.txt").read_bytes() == task_bytes
    assert (package / "owner.json").read_bytes() == owner_bytes

    restored = broker.request(
        "POST", "/v1/tasks/restore",
        body={"task_id": saved["task_id"], "revision": saved["revision"]},
    )
    assert restored == {"task_id": item["task_id"], "status": "restored", "preserved": True}
    assert (state_dir / "pending-manual-task.txt").read_bytes() == task_bytes
    assert (state_dir / "pending-manual-task-owner.json").read_bytes() == owner_bytes
    assert broker.request("GET", "/v1/tasks/archived")["tasks"][0]["status"] == "restored"



def test_posix_broker_blocks_active_lease_and_revokes_legacy_live_lease_on_restore(posix_broker):
    import hashlib

    state_dir, _socket_path, broker = posix_broker
    task = "active task lease must not be archived"
    task_bytes = task.encode("utf-8")
    now = time.time()
    owner_path = state_dir / "pending-manual-task-owner.json"
    task_path = state_dir / "pending-manual-task.txt"
    task_path.write_bytes(task_bytes)
    owner = {
        "schema_version": 2,
        "task_sha256": hashlib.sha256(task_bytes).hexdigest(),
        "submitted_run_id": "12400",
        "submitted_attempt": 1,
        "owner_run_id": "12400",
        "owner_attempt": 1,
        "created_at": now - 10,
        "claimed_at": now - 1,
        "claim_count": 4,
        "lease_epoch": 4,
        "lease_expires_at": now + 60,
        "source": "manual_dispatch",
    }
    owner_path.write_text(json.dumps(owner, sort_keys=True), encoding="utf-8")

    item = broker.request("GET", "/v1/tasks/pending")["tasks"][0]
    assert item["lease_epoch"] == 4
    assert item["lease_active"] is True
    assert "active_task_lease" in item["blockers"]
    with pytest.raises(broker.StateBrokerConflict) as conflict:
        broker.request(
            "POST", "/v1/tasks/archive",
            body={"task_id": item["task_id"], "revision": item["revision"]},
        )
    assert "active_task_lease" in conflict.value.blockers
    assert task_path.read_bytes() == task_bytes

    # Simulate a legacy archive created before lease enforcement. Its owner
    # record still contains a live lease, so restore must expire only the
    # active copy and must not revive the original worker.
    from engineering_module.application.task_lifecycle import _archive_root, _digest

    expired = {**owner, "lease_expires_at": now - 0.5}
    owner_path.write_text(json.dumps(expired, sort_keys=True), encoding="utf-8")
    expired_item = broker.request("GET", "/v1/tasks/pending")["tasks"][0]
    archived = broker.request(
        "POST", "/v1/tasks/archive",
        body={"task_id": expired_item["task_id"], "revision": expired_item["revision"]},
    )
    assert archived["status"] == "archived"

    package = _archive_root(state_dir) / expired_item["task_id"]
    archived_owner = {
        **expired,
        "claimed_at": time.time() - 1,
        "lease_expires_at": time.time() + 60,
    }
    archived_owner_raw = (json.dumps(archived_owner, sort_keys=True) + "\n").encode("utf-8")
    (package / "owner.json").write_bytes(archived_owner_raw)
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["owner_sha256"] = hashlib.sha256(archived_owner_raw).hexdigest()
    manifest["task_sha256"] = _digest(task_bytes)
    manifest_path.write_text(json.dumps(manifest, sort_keys=True) + "\n", encoding="utf-8")

    archived_item = broker.request("GET", "/v1/tasks/archived")["tasks"][0]
    assert archived_item["lease_active"] is True
    restored = broker.request(
        "POST", "/v1/tasks/restore",
        body={"task_id": archived_item["task_id"], "revision": archived_item["revision"]},
    )
    assert restored["status"] == "restored"
    active_owner = json.loads(owner_path.read_text(encoding="utf-8"))
    assert active_owner["lease_epoch"] == 5
    assert active_owner["claim_count"] == 5
    assert active_owner["lease_expires_at"] <= time.time()
    from engineering_module.domain.task_owner import validate_pending_task_owner_unlocked
    from engineering_module.infrastructure.state import durable_state_lock
    with durable_state_lock(state_dir):
        with pytest.raises(RuntimeError, match="fencing epoch is stale"):
            validate_pending_task_owner_unlocked(
                state_dir, task, "12400", 1, expected_lease_epoch=4,
            )
    active_item = broker.request("GET", "/v1/tasks/pending")["tasks"][0]
    assert active_item["lease_active"] is False


def test_posix_broker_task_archive_rejects_stale_revision_and_active_execution(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    _write_pending_task_fixture(state_dir)
    item = broker.request("GET", "/v1/tasks/pending")["tasks"][0]

    with pytest.raises(broker.StateBrokerConflict, match="revision is stale"):
        broker.request(
            "POST", "/v1/tasks/archive",
            body={"task_id": item["task_id"], "revision": "0" * 64},
        )
    assert (state_dir / "pending-manual-task.txt").exists()

    lock_path = state_dir / "repository-execution.lock"
    lock_path.write_bytes(b"0")
    import fcntl
    with lock_path.open("r+b") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            with pytest.raises(broker.StateBrokerConflict) as conflict:
                broker.request(
                    "POST", "/v1/tasks/archive",
                    body={"task_id": item["task_id"], "revision": item["revision"]},
                )
            assert "repository_execution_active" in conflict.value.blockers
            assert (state_dir / "pending-manual-task.txt").exists()
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)



def test_posix_broker_dispatch_admission_reservation_is_persistent_and_two_phase(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    first_id = "a" * 32
    second_id = "b" * 32

    acquired = broker.request(
        "POST", "/v1/dispatch-admission/acquire",
        body={"request_id": first_id},
    )
    assert acquired["acquired"] is True
    assert acquired["lease_seconds"] == 120
    with pytest.raises(broker.StateBrokerConflict) as conflict:
        broker.request(
            "POST", "/v1/dispatch-admission/acquire",
            body={"request_id": second_id},
        )
    assert "dispatch_reservation_active" in conflict.value.blockers

    released = broker.request(
        "POST", "/v1/dispatch-admission/complete",
        body={"request_id": first_id, "accepted": False},
    )
    assert released["completed"] is True
    acquired_again = broker.request(
        "POST", "/v1/dispatch-admission/acquire",
        body={"request_id": second_id},
    )
    assert acquired_again["acquired"] is True
    committed = broker.request(
        "POST", "/v1/dispatch-admission/complete",
        body={"request_id": second_id, "accepted": True},
    )
    assert committed["completed"] is True
    state = json.loads((state_dir / "workflow-dispatch-admission.json").read_text(encoding="utf-8"))
    assert state["schema_version"] == 1
    assert state["pending"] is None
    assert state["last_accepted_at"] > 0

    with pytest.raises(broker.StateBrokerConflict) as grace:
        broker.request(
            "POST", "/v1/dispatch-admission/acquire",
            body={"request_id": "c" * 32},
        )
    assert "dispatch_recently_accepted" in grace.value.blockers


def test_posix_broker_fails_closed_when_dispatch_admission_state_is_corrupt(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    (state_dir / "workflow-dispatch-admission.json").write_text(
        '{"schema_version":1,"last_accepted_at":"invalid","pending":null}',
        encoding="utf-8",
    )
    with pytest.raises(broker.StateBrokerError, match="dispatch_admission_state_invalid"):
        broker.request(
            "POST", "/v1/dispatch-admission/acquire",
            body={"request_id": "d" * 32},
        )



def test_posix_broker_recovers_expired_dispatch_reservation_with_fresh_grace(posix_broker):
    state_dir, _socket_path, broker = posix_broker
    now = time.time()
    (state_dir / "workflow-dispatch-admission.json").write_text(json.dumps({
        "schema_version": 1,
        "last_accepted_at": 0.0,
        "pending": {
            "request_id": "e" * 32,
            "created_at": now - 121.0,
            "lease_expires_at": now - 1.0,
        },
    }), encoding="utf-8")
    with pytest.raises(broker.StateBrokerConflict) as conflict:
        broker.request(
            "POST", "/v1/dispatch-admission/acquire",
            body={"request_id": "f" * 32},
        )
    assert "dispatch_recently_accepted" in conflict.value.blockers
    recovered = json.loads((state_dir / "workflow-dispatch-admission.json").read_text(encoding="utf-8"))
    assert recovered["pending"] is None
    assert recovered["last_accepted_at"] >= now - 1.0


def test_socket_is_not_world_accessible(posix_broker):
    _, socket_path, _ = posix_broker
    assert stat.S_IMODE(socket_path.stat().st_mode) == 0o600


@pytest.mark.skipif(sys.platform not in {"linux", "darwin"}, reason="Requires the installed POSIX broker")
def test_posix_broker_archive_serves_health_outside_the_checkout(tmp_path):
    from engineering_module.scripts.ensure_autonomous_state_broker_posix import _build_broker_archive

    archive_path = tmp_path / "broker.pyz"
    payload = _build_broker_archive(SERVICE)
    assert payload == _build_broker_archive(SERVICE)
    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(payload)) as zip_file:
        names = set(zip_file.namelist())
        assert "app/modules/__init__.py" in names
        assert "app/modules/autonomous_engineering/__init__.py" in names
        assert "app/modules/autonomous_engineering/infrastructure/native_config.py" in names
        assert "app/modules/autonomous_engineering/infrastructure/state_broker_config.py" in names
        assert "app/modules/autonomous_engineering/infrastructure/state_store.py" in names
        assert "app/modules/autonomous_engineering/application/task_lifecycle.py" in names
        assert "app/modules/autonomous_engineering/domain/state_broker_contract.py" in names
        assert "app/modules/autonomous_engineering/scripts/__init__.py" in names
        assert "app/modules/autonomous_engineering/scripts/autonomous_state_broker_service_posix.py" in names
        assert "app/autonomous_engineering_state.py" not in names
        assert "app/autonomous_engineering_state_store.py" not in names
        assert not any(name.startswith("app/host/") for name in names)
    archive_path.write_bytes(payload)
    state_dir = tmp_path / "state"
    state_dir.mkdir(mode=0o700)
    socket_path = tmp_path / "socket" / "broker.sock"
    with _run_posix_broker(state_dir, socket_path, service=archive_path, client_uid=os.geteuid() + 1, cwd=tmp_path):
        assert stat.S_IMODE(socket_path.stat().st_mode) == 0o620
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(2)
            client.connect(str(socket_path))
            client.sendall(b'{"version":1,"method":"GET","path":"/v1/health"}\n')
            with client.makefile("rb") as stream:
                response = json.loads(stream.readline())
        assert response["status"] == 200
        assert response["payload"]["ready"] is True


@pytest.mark.skipif(sys.platform not in {"linux", "darwin"}, reason="Requires kernel peer identity")
def test_posix_broker_denies_a_peer_before_dispatch(tmp_path):
    from engineering_module.scripts.autonomous_state_broker_service_posix import UnixSocketBroker

    server = UnixSocketBroker(None, tmp_path / "unused.sock", client_uid=os.geteuid() + 1)
    assert os.geteuid() in server.allowed_uids
    assert os.geteuid() + 1 in server.allowed_uids
    server.allowed_uids.remove(os.geteuid())
    client, peer = socket.socketpair()
    assert server.slots.acquire(blocking=False)
    with client, peer:
        server._serve_one(peer)
        response = json.loads(client.recv(4096))
    assert response == {"version": 1, "status": 403, "payload": {"error": "peer_not_authorized"}}
