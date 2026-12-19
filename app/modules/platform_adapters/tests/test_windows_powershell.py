from __future__ import annotations

import subprocess

from platform_module.adapters import windows_powershell


def test_powerShell_candidates_are_not_discovered_on_non_windows(monkeypatch):
    def unexpected_which(_name):
        raise AssertionError("PATH must not be inspected on non-Windows hosts")

    assert windows_powershell.windows_powershell_candidates(
        system="Linux",
        which=unexpected_which,
        environ={},
    ) == []


def test_powershell_path_candidates_prefer_core_over_desktop():
    found = {
        "pwsh.exe": r"C:\Program Files\PowerShell\7\pwsh.exe",
        "pwsh": None,
        "powershell.exe": r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
        "powershell": None,
    }

    candidates = windows_powershell.windows_powershell_candidates(
        system="Windows",
        which=found.get,
        environ={"WINDIR": ""},
    )

    assert candidates == [
        r"C:\Program Files\PowerShell\7\pwsh.exe",
        r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
    ]


def test_find_compatible_powershell_skips_failed_candidate_and_accepts_capability_report():
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if command[0] == "broken-pwsh.exe":
            return subprocess.CompletedProcess(command, 1, "", "probe failed")
        return subprocess.CompletedProcess(
            command,
            0,
            "startup noise\nPAA_PS|Core|7.5.1\n",
            "",
        )

    result = windows_powershell.find_compatible_powershell(
        ["broken-pwsh.exe", "working-pwsh.exe"],
        run=fake_run,
    )

    assert result == ("working-pwsh.exe", "Core 7.5.1")
    assert len(calls) == 2
    command, kwargs = calls[1]
    assert command[:4] == [
        "working-pwsh.exe",
        "-NoLogo",
        "-NoProfile",
        "-NonInteractive",
    ]
    assert command[4] == "-Command"
    assert kwargs["timeout"] == 6
    assert kwargs["shell"] is False
    assert kwargs["capture_output"] is True
    assert kwargs["check"] is False
    assert "Get-CimInstance" in command[5]
    assert "Set-Acl" in command[5]
    assert "sc.exe" in command[5]
    assert "icacls.exe" in command[5]


def test_find_compatible_powershell_rejects_unstructured_or_unsupported_probe_output():
    outputs = [
        "PAA_PS|Core|preview\n",
        "PAA_PS|Unknown|7.5.1\n",
        "PAA_PS|Core|7.5.1-extra\n",
        "PAA_PS|Core|7.5.1\n",
    ]

    for output in outputs:
        def fake_run(command, **_kwargs):
            return subprocess.CompletedProcess(command, 0, output, "")

        # The final well-formed record is the only acceptable report.
        result = windows_powershell.find_compatible_powershell(
            ["candidate.exe"],
            run=fake_run,
        )
        if output == "PAA_PS|Core|7.5.1\n":
            assert result == ("candidate.exe", "Core 7.5.1")
        else:
            assert result is None


def test_find_compatible_powershell_continues_after_timeout_or_os_error():
    calls = []

    def fake_run(command, **_kwargs):
        calls.append(command[0])
        if command[0] == "missing.exe":
            raise FileNotFoundError("not installed")
        if command[0] == "hung.exe":
            raise subprocess.TimeoutExpired(command, timeout=6)
        return subprocess.CompletedProcess(
            command, 0, "PAA_PS|Desktop|5.1.19041.1\n", ""
        )

    assert windows_powershell.find_compatible_powershell(
        ["missing.exe", "hung.exe", "desktop.exe"],
        run=fake_run,
    ) == ("desktop.exe", "Desktop 5.1.19041.1")
    assert calls == ["missing.exe", "hung.exe", "desktop.exe"]


def test_explicit_empty_environment_does_not_fall_back_to_process_environment(monkeypatch):
    monkeypatch.setenv("WINDIR", r"C:\Windows")
    monkeypatch.setattr(windows_powershell.os.path, "isfile", lambda _path: True)

    candidates = windows_powershell.windows_powershell_candidates(
        system="Windows",
        which=lambda _name: None,
        environ={},
    )

    # The host may discover PowerShell Core through its registry, but the
    # injected empty environment must not contribute Windows PowerShell paths.
    assert not any("WindowsPowerShell" in candidate for candidate in candidates)
