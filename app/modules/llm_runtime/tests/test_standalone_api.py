from __future__ import annotations

from fastapi.testclient import TestClient

from llm_runtime.adapters import ollama
from llm_runtime.api.app import create_app
from llm_runtime.api.security import require_loopback_client


def test_standalone_llm_runtime_api_owns_versioned_contract(monkeypatch):
    monkeypatch.setattr(ollama, "health", lambda: {"available": True, "model_count": 1, "error": None})
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "local-model"}])
    monkeypatch.setattr(ollama, "model_details", lambda model, context_tokens=None: {"name": model, "recommended_context_tokens": 2048})
    monkeypatch.setattr(ollama, "chat", lambda message, history=None, system_prompt=None, **kwargs: "generated")
    monkeypatch.setattr(ollama, "embed", lambda texts, model=None: [[0.1, 0.2] for _ in texts])
    monkeypatch.setattr(ollama, "runtime_diagnostics", lambda **kwargs: {"hardware": {"logical_cpu_count": 4}})

    app = create_app()
    app.dependency_overrides[require_loopback_client] = lambda: None
    with TestClient(app) as client:
        assert client.get("/healthz").json()["module"] == "llm_runtime"
        assert client.get("/api/llm/v1/health").json()["available"] is True
        assert client.get("/api/llm/v1/models").json()["models"][0]["name"] == "local-model"
        assert client.get("/api/llm/v1/models/local-model").json()["name"] == "local-model"
        chat = client.post("/api/llm/v1/chat", json={"message": "hello", "purpose": "chat"})
        assert chat.status_code == 200 and chat.json()["response"] == "generated"
        vectors = client.post("/api/llm/v1/embeddings", json={"texts": ["hello"]})
        assert vectors.status_code == 200 and vectors.json()["embeddings"] == [[0.1, 0.2]]
        diagnostics = client.get("/api/llm/v1/runtime-diagnostics")
        assert diagnostics.status_code == 200
        assert diagnostics.json()["hardware"]["logical_cpu_count"] == 4


def test_standalone_llm_runtime_api_rejects_remote_peer_without_token(monkeypatch):
    monkeypatch.delenv("LLM_RUNTIME_ALLOW_REMOTE", raising=False)
    monkeypatch.delenv("LLM_RUNTIME_API_TOKEN", raising=False)
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/api/llm/v1/models")
    assert response.status_code == 403


def test_standalone_llm_runtime_api_allows_explicit_remote_bearer(monkeypatch):
    token = "x" * 40
    monkeypatch.setenv("LLM_RUNTIME_ALLOW_REMOTE", "1")
    monkeypatch.setenv("LLM_RUNTIME_API_TOKEN", token)
    monkeypatch.setattr(ollama, "list_models", lambda: [])
    app = create_app()
    with TestClient(app, client=("203.0.113.10", 12345)) as client:
        denied = client.get("/api/llm/v1/models")
        allowed = client.get("/api/llm/v1/models", headers={"Authorization": f"Bearer {token}"})
    assert denied.status_code == 403
    assert allowed.status_code == 200
