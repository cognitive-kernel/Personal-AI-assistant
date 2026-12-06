from __future__ import annotations

import multiprocessing
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest

from app.modules.autonomous_engineering.infrastructure import broker_setup as setup



def _try_setup_process_lock_from_child(result_queue):
    with setup._setup_process_lock() as acquired:
        result_queue.put(acquired)


def test_broker_setup_is_idempotent_when_health_check_is_already_ready(monkeypatch):
    calls = []
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: True)
    monkeypatch.setattr(setup.subprocess, "run", lambda *args, **kwargs: calls.append(args))

    result = setup.setup_state_broker()

    assert result["ready"] is True
    assert result["already_ready"] is True
    assert calls == []


def test_windows_broker_setup_uses_the_selected_compatible_host(monkeypatch, tmp_path):
    health = iter((False, True))
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: next(health))
    monkeypatch.setattr(setup, "_repository_root", lambda: tmp_path)
    monkeypatch.setattr(setup.platform, "system", lambda: "Windows")
    command = [r"C:\PowerShell\pwsh.exe", "-NoLogo", "-File", str(tmp_path / "ensure.ps1")]
    monkeypatch.setattr(setup, "_windows_setup_command", lambda root: (command, "Core 8.x"))
    captured = {}

    def fake_run(actual, **kwargs):
        captured["command"] = actual
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(actual, 0, "ok", "")

    monkeypatch.setattr(setup.subprocess, "run", fake_run)

    result = setup.setup_state_broker()

    assert result["ready"] is True
    assert result["runtime"] == "Core 8.x"
    assert captured["command"] == command
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["stdin"] == subprocess.DEVNULL
    assert captured["kwargs"]["timeout"] == setup._SETUP_TIMEOUT_SECONDS


def test_broker_setup_reports_uac_cancellation_without_retrying(monkeypatch, tmp_path):
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: False)
    monkeypatch.setattr(setup, "_repository_root", lambda: tmp_path)
    monkeypatch.setattr(setup.platform, "system", lambda: "Windows")
    monkeypatch.setattr(setup, "_windows_setup_command", lambda root: (["pwsh.exe"], "Core 8.x"))
    monkeypatch.setattr(
        setup.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 1, "", "The operation was canceled by the user."
        ),
    )

    with pytest.raises(setup.BrokerSetupError) as error:
        setup.setup_state_broker()

    assert error.value.status_code == 403
    assert error.value.code == "STATE_BROKER_ELEVATION_CANCELLED"
    assert error.value.retryable is False


def test_broker_setup_reports_timeout_as_ambiguous_and_never_retries(monkeypatch, tmp_path):
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: False)
    monkeypatch.setattr(setup, "_repository_root", lambda: tmp_path)
    monkeypatch.setattr(setup.platform, "system", lambda: "Windows")
    monkeypatch.setattr(setup, "_windows_setup_command", lambda root: (["pwsh.exe"], "Core 8.x"))

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(setup.subprocess, "run", timeout)

    with pytest.raises(setup.BrokerSetupError) as error:
        setup.setup_state_broker()

    assert error.value.status_code == 504
    assert error.value.code == "STATE_BROKER_SETUP_TIMEOUT"
    assert error.value.retryable is False


def test_broker_setup_lock_rejects_a_concurrent_request(monkeypatch):
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: False)
    assert setup._SETUP_LOCK.acquire(blocking=False)
    try:
        with pytest.raises(setup.BrokerSetupError) as error:
            setup.setup_state_broker()
    finally:
        setup._SETUP_LOCK.release()

    assert error.value.status_code == 409
    assert error.value.code == "STATE_BROKER_SETUP_IN_PROGRESS"


def test_broker_setup_does_not_claim_success_when_post_install_health_fails(monkeypatch, tmp_path):
    health = iter((False, False))
    monkeypatch.setattr(setup, "_broker_is_healthy", lambda: next(health))
    monkeypatch.setattr(setup, "_repository_root", lambda: tmp_path)
    monkeypatch.setattr(setup.platform, "system", lambda: "Windows")
    monkeypatch.setattr(setup, "_windows_setup_command", lambda root: (["pwsh.exe"], "Core 8.x"))
    monkeypatch.setattr(
        setup.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 0, "", ""),
    )

    with pytest.raises(setup.BrokerSetupError) as error:
        setup.setup_state_broker()

    assert error.value.code == "STATE_BROKER_POST_INSTALL_HEALTH_FAILED"
    assert error.value.status_code == 503


def test_broker_setup_lock_excludes_a_second_process(monkeypatch, tmp_path):
    for key in ("TMP", "TEMP", "TMPDIR"):
        monkeypatch.setenv(key, str(tmp_path))
    monkeypatch.setattr(setup.tempfile, "tempdir", None)
    context = multiprocessing.get_context("spawn")
    result_queue = context.Queue()

    with setup._setup_process_lock() as acquired:
        assert acquired is True
        child = context.Process(
            target=_try_setup_process_lock_from_child,
            args=(result_queue,),
        )
        child.start()
        try:
            assert result_queue.get(timeout=20) is False
        finally:
            child.join(timeout=20)
            if child.is_alive():
                child.terminate()
                child.join(timeout=5)
            result_queue.close()
            result_queue.join_thread()
        assert child.exitcode == 0


@pytest.mark.skipif(os.name != "nt", reason="Windows named-mutex ownership is platform-specific")
def test_named_mutex_excludes_other_process_and_reports_abandoned_owner(tmp_path):
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if not powershell:
        pytest.skip("A supported PowerShell host is unavailable")

    mutex_name = "Global\\PersonalAIAssistant.StateBrokerSetup.Test." + uuid.uuid4().hex
    marker = tmp_path / "mutex-held.txt"
    release = tmp_path / "mutex-release.txt"
    exited = tmp_path / "mutex-owner-exited.txt"
    shutdown = tmp_path / "mutex-child-shutdown.txt"
    pid_file = tmp_path / "mutex-child.pid"
    child_script_path = tmp_path / "mutex-owner-child.ps1"
    parent_script_path = tmp_path / "mutex-owner-parent.ps1"

    def ps_quote(value):
        return str(value).replace("'", "''")

    child_script = (
        "$ErrorActionPreference = 'Stop'\n"
        "Add-Type -TypeDefinition @'\n"
        "using System.IO;\n"
        "using System.Threading;\n"
        "public static class StateBrokerMutexOwner {\n"
        "  private static Mutex heldMutex;\n"
        "  public static void Start(string name, string marker, string release, string exited) {\n"
        "    var thread = new Thread(() => {\n"
        "      heldMutex = new Mutex(false, name);\n"
        "      if (!heldMutex.WaitOne(0)) throw new System.Exception(\"mutex busy\");\n"
        "      File.WriteAllText(marker, \"held\");\n"
        "      while (!File.Exists(release)) Thread.Sleep(25);\n"
        "      File.WriteAllText(exited, \"exited\");\n"
        "      // Intentionally return without ReleaseMutex: the owning thread exits.\n"
        "    });\n"
        "    thread.IsBackground = true; thread.Start();\n"
        "  }\n"
        "}\n"
        "'@\n"
        "[StateBrokerMutexOwner]::Start('"
        + ps_quote(mutex_name) + "', '"
        + ps_quote(marker) + "', '"
        + ps_quote(release) + "', '"
        + ps_quote(exited) + "')\n"
        "while (-not [System.IO.File]::Exists('" + ps_quote(shutdown) + "')) {\n"
        "  Start-Sleep -Milliseconds 100\n"
        "}\n"
    )
    child_script_path.write_text(child_script, encoding="utf-8")

    parent_script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$child = Start-Process -FilePath '" + ps_quote(powershell) + "' "
        "-ArgumentList '-NoLogo -NoProfile -NonInteractive -File \"" + ps_quote(child_script_path) + "\"' "
        "-PassThru\n"
        "[System.IO.File]::WriteAllText('" + ps_quote(pid_file) + "', [string]$child.Id)\n"
        "$child.WaitForExit()\n"
        "exit $child.ExitCode\n"
    )
    parent_script_path.write_text(parent_script, encoding="utf-8")

    parent = subprocess.Popen(
        [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-File", str(parent_script_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    child_pid = None
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and (not marker.exists() or not pid_file.exists()):
            if parent.poll() is not None:
                stdout, stderr = parent.communicate(timeout=2)
                pytest.fail(f"Mutex-owning child exited early: {stdout} {stderr}")
            time.sleep(0.05)
        assert marker.exists(), "Elevated-child simulation did not acquire the named mutex"
        assert pid_file.exists(), "Parent did not publish the child process ID"
        child_pid = int(pid_file.read_text(encoding="utf-8").strip())

        competing_script = (
            "$mutex = [System.Threading.Mutex]::new($false, '" + mutex_name + "'); "
            "try { "
            "$acquired = $mutex.WaitOne(0); "
            "if ($acquired) { $mutex.ReleaseMutex(); exit 4 }; "
            "exit 2 "
            "} finally { $mutex.Dispose() }"
        )
        competing = subprocess.run(
            [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", competing_script],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert competing.returncode == 2, competing.stdout + competing.stderr

        # Simulate the Python/PowerShell parent timing out: terminate only the
        # parent while the independently started child continues to own the mutex.
        parent.terminate()
        parent.wait(timeout=5)
        still_locked = subprocess.run(
            [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", competing_script],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert still_locked.returncode == 2, still_locked.stdout + still_locked.stderr

        # Let the owning thread exit without ReleaseMutex. Its process remains
        # alive, so the next acquisition must report AbandonedMutexException.
        release.write_text("release", encoding="utf-8")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not exited.exists():
            time.sleep(0.025)
        assert exited.exists(), "Mutex-owning thread did not exit"

        abandoned_script = (
            "$mutex = [System.Threading.Mutex]::new($false, '" + mutex_name + "'); "
            "try { "
            "try { "
            "$acquired = $mutex.WaitOne(0); "
            "if ($acquired) { $mutex.ReleaseMutex(); exit 4 }; "
            "exit 2 "
            "} catch [System.Threading.AbandonedMutexException] { "
            "$mutex.ReleaseMutex(); exit 0 "
            "} "
            "} finally { $mutex.Dispose() }"
        )
        abandoned = subprocess.run(
            [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", abandoned_script],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        assert abandoned.returncode == 0, abandoned.stdout + abandoned.stderr

        shutdown.write_text("shutdown", encoding="utf-8")
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            check = subprocess.run(
                ["tasklist.exe", "/FI", f"PID eq {child_pid}", "/FO", "CSV", "/NH"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if str(child_pid) not in check.stdout:
                break
            time.sleep(0.1)
        else:
            pytest.fail("Elevated-child simulation did not exit after shutdown")
    finally:
        if parent.poll() is None:
            parent.terminate()
            try:
                parent.wait(timeout=5)
            except subprocess.TimeoutExpired:
                parent.kill()
                parent.wait(timeout=5)
        if child_pid is not None:
            subprocess.run(
                ["taskkill.exe", "/PID", str(child_pid), "/T", "/F"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        if parent.stdout:
            parent.stdout.close()
        if parent.stderr:
            parent.stderr.close()



def test_broker_setup_uses_only_module_owned_scripts():
    root = setup._repository_root()
    assert (root / "scripts" / "windows" / "ensure_autonomous_state_broker.ps1").is_file()
    assert (root / "scripts" / "ensure_autonomous_state_broker_posix.py").is_file()


def test_broker_setup_health_check_uses_module_owned_broker(monkeypatch):
    calls = []
    monkeypatch.setattr(setup, "health", lambda **kwargs: calls.append(kwargs) or True)
    assert setup._broker_is_healthy() is True
    assert calls == [{"timeout_ms": setup._HEALTH_TIMEOUT_MS, "verify": True}]
