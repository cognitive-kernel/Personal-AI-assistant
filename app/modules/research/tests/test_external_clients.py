import json

from app.modules.research.infrastructure import chat_audit_client, experience_client, ollama_client


class _Response:
    def __init__(self, value): self.value = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, size=-1): return self.value[:size]


class _Opener:
    def __init__(self, response): self.response=response; self.requests=[]
    def open(self, request, timeout): self.requests.append((request, timeout)); return _Response(self.response)


def test_chat_audit_client_sends_versioned_contract_and_validates_id(monkeypatch):
    monkeypatch.setattr(chat_audit_client, "_origin", lambda: "http://127.0.0.1:8000")
    monkeypatch.setenv("CHAT_API_TOKEN", "audit-token")
    opener = _Opener({"contract_version": 1, "id": 12})
    monkeypatch.setattr(chat_audit_client, "build_opener", lambda *_args: opener)
    result = chat_audit_client.record_research_run(
        question="question", answer="answer", sources=[], review_status="passed_model_assisted"
    )
    assert result == 12
    request, timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:8000/api/chat/v1/research-audit"
    assert request.get_header("X-contract-version") == "1"
    assert request.get_header("Authorization") == "Bearer audit-token"
    assert timeout == chat_audit_client._TIMEOUT


def test_experience_client_uses_versioned_search_and_fails_empty(monkeypatch):
    monkeypatch.setattr(experience_client, "_origin", lambda: "http://127.0.0.1:8000")
    opener = _Opener({"verified": [{"id": 3}], "unverified": []})
    monkeypatch.setattr(experience_client, "build_opener", lambda *_args: opener)
    assert experience_client.search_relevant_experiences("python") == [{"id": 3}]
    request, _timeout = opener.requests[0]
    assert request.full_url.startswith("http://127.0.0.1:8000/api/experience/v1/experiences/search?")
    assert request.get_header("X-contract-version") == "1"


def test_ollama_client_uses_its_own_configured_endpoint(monkeypatch):
    monkeypatch.setenv("RESEARCH_OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("RESEARCH_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    opener = _Opener({"message": {"content": "generated"}})
    monkeypatch.setattr(ollama_client, "build_opener", lambda *_args: opener)
    assert ollama_client.chat("hello", system_prompt="system") == "generated"
    request, _timeout = opener.requests[0]
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    payload = json.loads(request.data)
    assert payload["model"] == "test-model"
    assert payload["messages"][0] == {"role": "system", "content": "system"}


def test_ollama_client_invalid_timeout_uses_safe_default(monkeypatch):
    monkeypatch.setenv("RESEARCH_OLLAMA_MODEL", "test-model")
    monkeypatch.setenv("RESEARCH_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("RESEARCH_OLLAMA_TIMEOUT_SECONDS", "not-a-number")
    opener = _Opener({"message": {"content": "generated"}})
    monkeypatch.setattr(ollama_client, "build_opener", lambda *_args: opener)
    assert ollama_client.chat("hello") == "generated"
    _request, timeout = opener.requests[0]
    assert timeout == 45.0
