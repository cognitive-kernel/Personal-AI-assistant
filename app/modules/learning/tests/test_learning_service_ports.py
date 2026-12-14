from __future__ import annotations

import pytest

from learning_module.application import learning_service as service
from learning_module.infrastructure.ollama_client import OllamaError, chat


def test_learning_service_reads_module_owned_settings(monkeypatch):
    monkeypatch.setenv("LEARNING_SOURCE_MAX_CHARS", "24000")
    assert service.get_settings()["learning_source_max_chars"] == 24000


def test_learning_service_has_no_host_port_registry_dependency():
    assert "port_proxy" not in service.__dict__
    assert "get_port" not in service.__dict__


def test_module_owned_ollama_client_reports_unavailable_endpoint(monkeypatch):
    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LEARNING_OLLAMA_TIMEOUT_SECONDS", "1")
    with pytest.raises(OllamaError, match="unavailable"):
        chat("test", purpose="learning")

def test_learning_error_summary_never_persists_raw_exception_details():
    secret_response = "Authorization: Bearer secret-token; upstream body=private"
    summary = service._safe_learning_error_summary(RuntimeError(secret_response))

    assert summary == "Learning job failed (RuntimeError)."
    assert secret_response not in summary


def test_learning_preparation_error_summary_uses_only_exception_type():
    secret_response = "provider returned private response details"
    summary = service._safe_learning_error_summary(
        ValueError(secret_response), stage="Learning preparation"
    )

    assert summary == "Learning preparation failed (ValueError)."
    assert secret_response not in summary

