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
