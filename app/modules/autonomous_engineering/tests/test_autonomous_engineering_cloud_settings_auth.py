from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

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


def test_cloud_settings_commands_fail_closed_without_machine_identity(monkeypatch):
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", raising=False)
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", raising=False)
    monkeypatch.setattr(host_adapter._github_app_auth, "get_installation_token", lambda: None)
    monkeypatch.setattr(
        host_adapter,
        "_run",
        lambda *args, **kwargs: pytest.fail("cloud settings must never use a human GitHub CLI session"),
    )

    result = host_adapter._cloud_settings_run(["gh", "variable", "list"])

    assert result is not None
    assert result.returncode != 0
    assert "machine identity" in result.stderr.lower()


def test_cloud_task_dispatch_rejects_missing_app_identity_without_human_cli_fallback(monkeypatch):
    monkeypatch.setattr(host_adapter, "_repository", lambda: "cognitive-kernel/Personal-AI-assistant")
    monkeypatch.setattr(host_adapter._github_app_auth, "get_installation_token", lambda: None)
    monkeypatch.setattr(
        host_adapter,
        "_authenticated_gh",
        lambda: pytest.fail("cloud dispatch must never use a human GitHub CLI session"),
    )

    with pytest.raises(HTTPException) as error:
        host_adapter._dispatch_cloud_task(SimpleNamespace(task="یک تغییر آزمایشی", model=""))

    assert error.value.status_code == 503
    assert "GitHub App" in error.value.detail
