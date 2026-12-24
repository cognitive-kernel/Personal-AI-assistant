from __future__ import annotations

from engineering_module.scripts import autonomous_engineering_codex_config as config


def test_local_codex_task_budget_allows_slow_cpu_inference():
    assert config.CODEX_TASK_TIMEOUT_SECONDS == 1800


def _overrides(arguments: list[str]) -> set[str]:
    return {
        arguments[index + 1]
        for index, value in enumerate(arguments[:-1])
        if value == "-c"
    }


def test_task_stream_uses_long_first_token_window_without_nested_provider_retries(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "65536")
    monkeypatch.setenv("CODEX_WINDOWS_SANDBOX_BACKEND", "mxc")
    monkeypatch.delenv("CODEX_MODEL_REASONING_EFFORT", raising=False)
    monkeypatch.setattr(config.tempfile, "gettempdir", lambda: str(tmp_path))

    arguments = config.codex_arguments(
        "gpt-oss:20b-codex-ctx65536",
        str(tmp_path / "codex-report-1.md"),
    )
    overrides = _overrides(arguments)

    assert "model_providers.ollama-local.stream_idle_timeout_ms=900000" in overrides
    assert "model_providers.ollama-local.stream_max_retries=0" in overrides
    assert "model_providers.ollama-local.request_max_retries=0" in overrides
    assert not any("stream_idle_timeout_ms=120000" in value for value in overrides)


def test_sandbox_smoke_keeps_its_strict_short_stream_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "65536")
    monkeypatch.setenv("CODEX_WINDOWS_SANDBOX_BACKEND", "mxc")
    monkeypatch.delenv("CODEX_MODEL_REASONING_EFFORT", raising=False)
    monkeypatch.setattr(config.tempfile, "gettempdir", lambda: str(tmp_path))

    arguments = config.codex_arguments(
        "gpt-oss:20b-codex-ctx65536",
        str(tmp_path / "codex-sandbox-smoke-report.md"),
    )
    overrides = _overrides(arguments)

    assert "model_providers.ollama-local.stream_idle_timeout_ms=120000" in overrides
    assert "model_providers.ollama-local.stream_max_retries=0" in overrides
    assert "model_providers.ollama-local.request_max_retries=0" in overrides
    assert not any("stream_idle_timeout_ms=900000" in value for value in overrides)



def test_report_only_codex_attempt_can_override_runner_timeout():
    command = config.codex_command("codex", ["exec", "--output-last-message", "report.md"], timeout_seconds=600)
    assert command[command.index("--timeout-seconds") + 1] == "600"


def test_codex_runner_rejects_invalid_timeout_override():
    import pytest

    for invalid in (0, -1, True, "600"):
        with pytest.raises(ValueError, match="positive integer"):
            config.codex_command("codex", ["exec"], timeout_seconds=invalid)


def test_remote_provider_builds_codex_config_without_windows_or_local_ollama(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "32768")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROVIDER", "hosted")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV", "HOSTED_LLM_TOKEN")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API", "responses")
    monkeypatch.delenv("CODEX_MODEL_REASONING_EFFORT", raising=False)
    monkeypatch.setattr(config.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(config, "_is_windows_runtime", lambda: False)

    arguments = config.codex_arguments("model-x", str(tmp_path / "report.md"))
    overrides = _overrides(arguments)

    assert 'model_provider="hosted"' in arguments
    assert 'model_providers.hosted.base_url="https://llm.example.test/v1/"' in overrides
    assert 'model_providers.hosted.env_key="HOSTED_LLM_TOKEN"' in overrides
    assert not any("ollama-local" in value for value in overrides)
    assert not any("windows.sandbox" in value for value in overrides)
