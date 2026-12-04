import json

from learning_module.infrastructure.knowledge_client import review_answer_claims


def test_knowledge_client_fails_closed_when_dependency_is_not_configured(monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    result = review_answer_claims("Question", "Answer", [{"url": "https://docs.example.org", "title": "Docs", "content": "A sufficiently long source excerpt for review."}])
    assert result["passed"] is False
    assert result["overall"] == "insufficient_evidence"
    assert result["error"] == "knowledge_service_disabled_or_invalid_endpoint"


def test_knowledge_client_rejects_non_loopback_endpoint(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://example.com:8000")
    result = review_answer_claims("Question", "Answer", [{"url": "https://docs.example.org", "title": "Docs", "content": "A sufficiently long source excerpt for review."}])
    assert result["passed"] is False
    assert result["error"] == "knowledge_service_disabled_or_invalid_endpoint"


def test_knowledge_client_sends_versioned_contract_to_loopback_service(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({"contract_version": 1, "result": {
                "passed": True, "overall": "supported", "claims": [],
            }}).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    result = knowledge_client.review_answer_claims(
        "Question", "Answer", [{"url": "https://docs.example.org", "title": "Docs", "content": "A sufficiently long source excerpt for review."}],
    )
    assert result["passed"] is True
    assert captured["url"] == "http://127.0.0.1:8123/api/factual-knowledge/v1/claim-review"
    assert captured["payload"]["contract_version"] == 1
    assert captured["timeout"] == 4.0
