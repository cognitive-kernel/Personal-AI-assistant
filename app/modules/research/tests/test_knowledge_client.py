import json

from research.infrastructure.knowledge_client import (
    retrieve_factual_knowledge_context,
    review_answer_claims,
)


def test_research_knowledge_client_fails_closed_when_disabled(monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    assert retrieve_factual_knowledge_context(
        "query", domain="python", environment_name="python", environment_version="3.12"
    ) == []
    result = review_answer_claims("Question", "Answer", [{"url": "https://docs.example.org", "title": "Docs", "content": "A sufficiently long source excerpt for review."}])
    assert result["passed"] is False
    assert result["overall"] == "insufficient_evidence"


def test_research_knowledge_client_rejects_non_loopback_endpoint(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "https://example.com")
    assert retrieve_factual_knowledge_context(
        "query", domain="python", environment_name="python", environment_version="3.12"
    ) == []


def test_research_knowledge_client_uses_versioned_retrieval_contract(monkeypatch):
    from research.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({"contract_version": 1, "items": []}).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    assert retrieve_factual_knowledge_context(
        "query", domain="python", environment_name="python", environment_version="3.12"
    ) == []
    assert captured["payload"]["contract_version"] == 1
    assert captured["url"].endswith("/api/factual-knowledge/v1/retrieval")
