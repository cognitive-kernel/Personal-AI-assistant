import json

from experience.infrastructure import learning_client


def test_learning_client_retrieves_versioned_retained_knowledge(monkeypatch):
    monkeypatch.setenv("EXPERIENCE_LEARNING_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({"contract_version": 1, "item": {
                "id": 5, "topic": "SQLite transactions", "content": "A retained verified knowledge item.",
                "version": 2, "status": "retained",
            }}).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["headers"] = dict(request.header_items())
            captured["timeout"] = timeout
            captured["request"] = request
            return Response()

    monkeypatch.setattr(learning_client, "build_opener", lambda *_args: Opener())
    item = learning_client.get_retained_knowledge_item(5)
    assert item["id"] == 5
    assert captured["url"].endswith("/api/learning/v1/retained-knowledge/get")
    request = captured["request"]
    assert request.get_method() == "POST"
    assert json.loads(request.data) == {"version": 1, "knowledge_id": 5}
    assert captured["headers"]["X-contract-version"] == "1"
    assert captured["timeout"] == 4.0


def test_learning_client_fails_closed_when_dependency_is_disabled_or_invalid(monkeypatch):
    monkeypatch.delenv("EXPERIENCE_LEARNING_API_BASE_URL", raising=False)
    assert learning_client.get_retained_knowledge_item(5) is None
    monkeypatch.setenv("EXPERIENCE_LEARNING_API_BASE_URL", "http://example.com:8123")
    assert learning_client.get_retained_knowledge_item(5) is None
    assert learning_client.get_retained_knowledge_item(True) is None
