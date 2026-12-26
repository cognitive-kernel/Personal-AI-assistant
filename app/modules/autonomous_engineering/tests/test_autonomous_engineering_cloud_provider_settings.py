from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from engineering_module.domain.settings import (
    get_cloud_provider_settings,
    save_cloud_provider_settings,
)


class FakeGitHub:
    def __init__(self, *, secret_configured=False):
        self.secret_configured = secret_configured
        self.commands = []
        self.secret_input = None
        self.variables = []

    def which(self, name):
        return "/usr/bin/gh" if name == "gh" else None

    def run(self, command, timeout=8, input_text=None):
        self.commands.append((list(command), input_text))
        if command[1:3] == ["auth", "status"]:
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if command[1:3] == ["variable", "list"]:
            return SimpleNamespace(returncode=0, stdout="[]", stderr="")
        if command[1:3] == ["secret", "list"]:
            rows = [{"name": "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY"}] if self.secret_configured else []
            return SimpleNamespace(returncode=0, stdout=json.dumps(rows), stderr="")
        if command[1:3] == ["secret", "set"]:
            self.secret_input = input_text
            self.secret_configured = True
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(f"Unexpected command: {command}")


def payload(**overrides):
    values = {
        "base_url": "https://api.example.test/v1",
        "wire_api": "responses",
        "model": "model-x",
        "context_length": "32768",
        "api_key": "test-secret-value",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_save_cloud_provider_settings_writes_variables_and_secret_without_echoing_key():
    github = FakeGitHub()
    saved = []
    result = save_cloud_provider_settings(
        payload(),
        which=github.which,
        run_command=github.run,
        save_repository_variables=lambda gh, values: saved.append((gh, values)),
        repository="cognitive-kernel/Personal-AI-assistant",
    )

    assert result["saved"] is True
    assert result["api_key_configured"] is True
    assert github.secret_input == "test-secret-value"
    secret_command = next(command for command, _ in github.commands if "secret" in command)
    assert "test-secret-value" not in secret_command
    assert saved[0][1] == (
        ("AUTONOMOUS_ENGINEERING_PROVIDER", "openai-compatible"),
        ("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL", "https://api.example.test/v1"),
        ("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API", "responses"),
        ("AUTONOMOUS_ENGINEERING_MODEL", "model-x"),
        ("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "32768"),
    )


def test_existing_secret_can_be_preserved_without_resending_it():
    github = FakeGitHub(secret_configured=True)
    save_cloud_provider_settings(
        payload(api_key=""),
        which=github.which,
        run_command=github.run,
        save_repository_variables=lambda *_: None,
        repository="cognitive-kernel/Personal-AI-assistant",
    )
    assert not any("secret" in command and "set" in command for command, _ in github.commands)


@pytest.mark.parametrize("base_url", [
    "http://api.example.test/v1",
    "https://user:password@api.example.test/v1",
    "https://api.example.test/v1?token=secret",
    "https://api.example.test/v1#fragment",
])
def test_cloud_provider_rejects_unsafe_urls(base_url):
    github = FakeGitHub()
    with pytest.raises(HTTPException) as error:
        save_cloud_provider_settings(
            payload(base_url=base_url),
            which=github.which,
            run_command=github.run,
            save_repository_variables=lambda *_: None,
            repository="cognitive-kernel/Personal-AI-assistant",
        )
    assert error.value.status_code == 422


def test_first_configuration_requires_api_key():
    github = FakeGitHub(secret_configured=False)
    with pytest.raises(HTTPException) as error:
        save_cloud_provider_settings(
            payload(api_key=""),
            which=github.which,
            run_command=github.run,
            save_repository_variables=lambda *_: None,
            repository="cognitive-kernel/Personal-AI-assistant",
        )
    assert error.value.status_code == 422


def test_get_cloud_provider_settings_reports_only_secret_presence():
    github = FakeGitHub(secret_configured=True)
    result = get_cloud_provider_settings(
        which=github.which,
        run_command=github.run,
        repository="cognitive-kernel/Personal-AI-assistant",
    )
    assert result["api_key_configured"] is True
    assert "api_key" not in result
