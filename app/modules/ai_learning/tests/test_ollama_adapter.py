from __future__ import annotations

import json

import pytest

from ai_learning.adapters import ollama
from ai_learning.application import service


class _Response:
    def __init__(self, value: bytes):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        return self.value[:size]


class _Opener:
    def __init__(self, response: bytes):
        self.response = response
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        return _Response(self.response)


def test_module_owned_ollama_adapter_sends_bounded_versioned_input(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("AI_LEARNING_OLLAMA_TIMEOUT_SECONDS", "5")
    opener = _Opener(json.dumps({"embeddings": [[0.1, 0.2], [0.3, 0.4]]}).encode())
    monkeypatch.setattr(ollama.urllib.request, "build_opener", lambda *_args: opener)

    result = ollama.embed(["first text", "second text"], model="nomic-embed-text")

    assert result == [[0.1, 0.2], [0.3, 0.4]]
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:11434/api/embed"
    assert json.loads(request.data) == {
        "model": "nomic-embed-text",
        "input": ["first text", "second text"],
    }
    assert timeout == 5.0


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://192.0.2.10:11434",
        "https://192.0.2.10:11434",
        "https://ollama.example.test:11434",
    ],
)
def test_module_owned_ollama_adapter_rejects_every_non_loopback_endpoint(monkeypatch, endpoint):
    monkeypatch.setenv("AI_LEARNING_OLLAMA_BASE_URL", endpoint)
    monkeypatch.setattr(
        ollama.urllib.request,
        "build_opener",
        lambda *_args: pytest.fail("non-loopback endpoint must be rejected before network setup"),
    )
    with pytest.raises(ollama.OllamaEmbeddingUnavailable):
        ollama.embed(["text"], model="model")


def test_module_owned_ollama_adapter_rejects_inconsistent_or_non_finite_vectors(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    opener = _Opener(b'{"embeddings":[[0.1,0.2],[0.3]]}')
    monkeypatch.setattr(ollama.urllib.request, "build_opener", lambda *_args: opener)
    with pytest.raises(ollama.OllamaEmbeddingUnavailable):
        ollama.embed(["one", "two"], model="model")

    opener = _Opener(b'{"embeddings":[[NaN]]}')
    monkeypatch.setattr(ollama.urllib.request, "build_opener", lambda *_args: opener)
    with pytest.raises(ollama.OllamaEmbeddingUnavailable):
        ollama.embed(["one"], model="model")


def test_module_owned_ollama_adapter_rejects_oversized_response(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    opener = _Opener(b"x" * (ollama._MAX_RESPONSE_BYTES + 1))
    monkeypatch.setattr(ollama.urllib.request, "build_opener", lambda *_args: opener)
    with pytest.raises(ollama.OllamaEmbeddingUnavailable):
        ollama.embed(["text"], model="model")


def test_service_uses_its_own_embedding_adapter_without_host_ports(monkeypatch):
    monkeypatch.setattr(service, "_EMBEDDING_PROVIDER", None)
    captured = {}
    monkeypatch.setattr(
        ollama, "embed",
        lambda texts, *, model: captured.update(texts=texts, model=model) or [[1.0, 0.0]],
    )
    assert service.ollama_embed(["standalone input"], model="local-model") == [[1.0, 0.0]]
    assert captured == {"texts": ["standalone input"], "model": "local-model"}


def test_service_uses_environment_defaults_without_host_settings(monkeypatch):
    monkeypatch.setattr(service, "_SETTINGS_PROVIDER", None)
    monkeypatch.setenv("AI_LEARNING_OLLAMA_EMBEDDING_MODEL", "custom-embedding")
    settings = service.get_settings()
    assert settings["ollama_embedding_model"] == "custom-embedding"
