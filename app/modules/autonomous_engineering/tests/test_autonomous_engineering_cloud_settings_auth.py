from __future__ import annotations

from types import SimpleNamespace

from engineering_module.api import host_adapter


def test_cloud_settings_commands_use_service_installation_token_file(monkeypatch, tmp_path):
    token_file = tmp_path / "github-app-token"
    token_file.write_text("installation-token", encoding="utf-8")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", str(token_file))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", raising=False)

    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["env"] = kwargs["env"]
        captured["input"] = kwargs["input"]
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(host_adapter.subprocess, "run", fake_run)
    result = host_adapter._cloud_settings_run(["gh", "secret", "list"], input_text=None)

    assert result.returncode == 0
    assert captured["env"]["GH_TOKEN"] == "installation-token"
    assert "installation-token" not in captured["command"]


def test_cloud_settings_commands_fall_back_to_existing_cli_auth(monkeypatch):
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", raising=False)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", raising=False)
    expected = SimpleNamespace(returncode=0)
    monkeypatch.setattr(host_adapter, "_run", lambda *args, **kwargs: expected)

    assert host_adapter._cloud_settings_run(["gh", "variable", "list"]) is expected
