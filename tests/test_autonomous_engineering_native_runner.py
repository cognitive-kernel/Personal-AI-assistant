from types import SimpleNamespace

import pytest

from app import autonomous_engineering_native_runner as native_runner


@pytest.mark.parametrize(
    ("evidence", "expected"),
    [
        ([], "not_found"),
        (["verified"], "verified"),
        (["verified", "verified"], "ambiguous"),
        (["verified", "unverifiable"], "unverifiable"),
        (["mismatch"], "mismatch"),
        (["verified", "mismatch"], "ambiguous"),
        (["suspended", "mismatch"], "ambiguous"),
        (["suspended"], "suspended"),
        (["verified", "suspended"], "ambiguous"),
    ],
)
def test_native_runner_projects_local_ownership_without_enabling_workflow(tmp_path, monkeypatch, evidence, expected):
    monkeypatch.setattr(native_runner, "_windows_directory_owner_sid", lambda _path: b"owner")
    monkeypatch.setattr(native_runner, "_windows_process_user_sid", lambda _pid: b"owner")
    processes = [SimpleNamespace(info={"name": "Runner.Listener"}, evidence=item) for item in evidence]
    monkeypatch.setattr(native_runner.psutil, "process_iter", lambda attrs: iter(processes))
    monkeypatch.setattr(native_runner, "_inspect_listener", lambda process, root: process.evidence)
    result = native_runner.native_runner_status(lambda: tmp_path)
    assert result["local_ownership"] == expected
    assert result["running"] is (expected == "verified")
    assert set(result) == {"local_ownership", "running", "process_detected"}


@pytest.mark.parametrize(
    ("fresh_started_at", "fresh_status", "expected"),
    [(200.0, "running", "unverifiable"), (100.0, native_runner.psutil.STATUS_STOPPED, "suspended")],
)
def test_native_runner_rechecks_process_after_inspection(tmp_path, monkeypatch, fresh_started_at, fresh_status, expected):
    process = SimpleNamespace(
        pid=53, create_time=lambda: 100.0, exe=lambda: str(tmp_path / "Runner.Listener"),
        status=lambda: "running", is_running=lambda: True,
        environ=lambda: {
            "AUTONOMOUS_ENGINEERING_STATE_BACKEND": "native",
            "AUTONOMOUS_ENGINEERING_PROGRESS_DIR": str(tmp_path),
        },
    )
    monkeypatch.setattr(native_runner, "_same_process_user", lambda process: True)
    monkeypatch.setattr(native_runner.psutil, "Process", lambda _pid: SimpleNamespace(
        create_time=lambda: fresh_started_at, is_running=lambda: True, status=lambda: fresh_status,
    ))
    assert native_runner._inspect_listener(process, tmp_path) == expected



@pytest.mark.parametrize("owner_read_fails", [False, True])
def test_windows_native_runner_requires_readable_current_user_root(tmp_path, monkeypatch, owner_read_fails):
    def read_owner(path):
        assert path == tmp_path.resolve()
        if owner_read_fails:
            raise PermissionError("ACL unavailable")
        return b"other-user"

    monkeypatch.setattr(native_runner, "os", SimpleNamespace(name="nt", getpid=lambda: 42))
    monkeypatch.setattr(native_runner, "_windows_directory_owner_sid", read_owner)
    monkeypatch.setattr(native_runner, "_windows_process_user_sid", lambda _pid: b"current-user")
    monkeypatch.setattr(native_runner.psutil, "process_iter", lambda *_: pytest.fail("ownership not proved"))
    result = native_runner.native_runner_status(lambda: tmp_path)
    assert result == {
        "running": False,
        "process_detected": False,
        "local_ownership": "unverifiable" if owner_read_fails else "mismatch",
    }



def test_native_runner_root_defaults_inside_current_user_data(monkeypatch, tmp_path):
    import platformdirs

    monkeypatch.setattr(platformdirs, "user_data_path", lambda *args, **kwargs: tmp_path)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_RUNNER_ROOT", raising=False)
    assert native_runner._configured_runner_root() == tmp_path / "actions-runner"


def test_native_runner_rejects_machine_wide_install_root(monkeypatch, tmp_path):
    import platformdirs

    user_data = tmp_path / "user-data"
    user_data.mkdir()
    monkeypatch.setattr(platformdirs, "user_data_path", lambda *args, **kwargs: user_data)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RUNNER_ROOT", str(tmp_path / "ProgramData" / "runner"))
    with pytest.raises(RuntimeError, match="inside"):
        native_runner._configured_runner_root()


def test_native_runner_launch_requires_registered_owner_labels(tmp_path):
    import json

    root = tmp_path / "runner"
    (root / "bin").mkdir(parents=True)
    (root / ".runner").write_text(json.dumps({
        "labels": [
            {"name": "self-hosted"}, {"name": "Windows"}, {"name": "X64"},
            {"name": "ollama"}, {"name": "autonomous-state-owner"},
        ]
    }), encoding="utf-8")
    (root / "run.sh").write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
    (root / "bin" / "Runner.Listener").write_text("", encoding="utf-8")
    assert native_runner._runner_launch_command(root) == ["/bin/bash", str(root / "run.sh")]


def test_native_runner_start_is_idempotent_when_same_user_listener_is_verified(monkeypatch):
    monkeypatch.setattr(native_runner, "native_runner_status", lambda _provider: {
        "running": True, "process_detected": True, "local_ownership": "verified"
    })
    monkeypatch.setattr(
        native_runner, "provision_native_runner",
        lambda: pytest.fail("An already-running native Runner must not be provisioned again."),
    )
    result = native_runner.start_native_runner()
    assert result == {"started": False, "already_running": True, "ownership": "verified"}
