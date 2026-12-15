import json

from platform_module import cli


def test_cli_emits_versioned_json_diagnostics(monkeypatch, capsys):
    monkeypatch.setattr(cli.platform, "system", lambda: "Linux")
    monkeypatch.setattr(cli.platform, "release", lambda: "test-release")
    monkeypatch.setattr(cli.platform, "machine", lambda: "x86_64")
    monkeypatch.setattr(cli, "detect_hardware", lambda: {"logical_cpu_count": 8})
    monkeypatch.setattr(cli, "windows_powershell_candidates", lambda: [])
    monkeypatch.setattr(cli, "find_compatible_powershell", lambda _candidates: None)

    assert cli.main([]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload == {
        "contract": "platform-adapters.diagnostics.v1",
        "platform": {"system": "Linux", "release": "test-release", "machine": "x86_64"},
        "hardware": {"logical_cpu_count": 8},
        "powershell": {
            "supported": False,
            "compatible": False,
            "path": None,
            "version": None,
        },
    }


def test_cli_probes_powershell_only_on_windows(monkeypatch, capsys):
    monkeypatch.setattr(cli.platform, "system", lambda: "Windows")
    monkeypatch.setattr(cli.platform, "release", lambda: "11")
    monkeypatch.setattr(cli.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(cli, "detect_hardware", lambda: {"logical_cpu_count": 4})
    monkeypatch.setattr(cli, "windows_powershell_candidates", lambda: ["pwsh.exe"])
    monkeypatch.setattr(cli, "find_compatible_powershell", lambda candidates: (candidates[0], "Core 7.5.0"))

    assert cli.main([]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["powershell"] == {
        "supported": True,
        "compatible": True,
        "path": "pwsh.exe",
        "version": "Core 7.5.0",
    }
