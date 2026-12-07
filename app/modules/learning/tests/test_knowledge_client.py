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


def test_knowledge_retrieval_uses_versioned_loopback_contract(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({"contract_version": 1, "items": [{
                "id": 7, "claim": "SQLite supports transactions", "status": "eligible_verified_factual_knowledge",
                "sources": [{"url": "https://sqlite.org/lang_transaction.html", "sha256": "a" * 64, "excerpt": "SQLite transaction documentation excerpt."}],
                "passing_tests": [{"name": "transaction test", "environment": "sqlite 3", "result": "passed"}],
            }]}).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    items = knowledge_client.retrieve_factual_knowledge(
        "SQLite transaction", domain="sqlite", environment_name="sqlite", environment_version="3"
    )
    assert len(items) == 1 and items[0]["id"] == 7
    assert captured["url"].endswith("/api/factual-knowledge/v1/retrieval")
    assert captured["payload"]["contract_version"] == 1
    assert captured["timeout"] == 4.0


def test_knowledge_retrieval_degrades_to_empty_when_disabled_or_contract_invalid(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    assert knowledge_client.retrieve_factual_knowledge(
        "SQLite", domain="sqlite", environment_name="sqlite", environment_version="3"
    ) == []
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":99,"items":[]}'

    class Opener:
        def open(self, *_args, **_kwargs): return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    assert knowledge_client.retrieve_factual_knowledge(
        "SQLite", domain="sqlite", environment_name="sqlite", environment_version="3"
    ) == []


def test_knowledge_client_persists_reviewed_claims_through_versioned_contract(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"persisted_claim_count":1}'

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    count = knowledge_client.persist_reviewed_claims(
        topic="SQLite transactions", environment_name="sqlite", environment_version="3",
        version_specificity="explicit_topic_version", reviewer="review-model",
        sources=[{"url": "https://sqlite.org/transactions", "title": "Docs", "content": "A sufficiently long source excerpt describing SQLite transaction behavior."}],
        claims=[{"claim": "SQLite transaction claim", "evidence_urls": [], "evidence_quotes": []}],
    )
    assert count == 1
    assert captured["url"].endswith("/api/factual-knowledge/v1/claims/persist-reviewed")
    assert captured["payload"]["contract_version"] == 1
    assert captured["timeout"] == 4.0


def test_knowledge_client_persistence_falls_back_when_disabled(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    assert knowledge_client.persist_reviewed_claims(
        topic="SQLite", environment_name="sqlite", environment_version="3",
        version_specificity="explicit_topic_version", reviewer="review-model",
        sources=[{"url": "https://sqlite.org/transactions", "content": "A sufficiently long source excerpt describing SQLite transaction behavior."}],
        claims=[{"claim": "SQLite transaction claim"}],
    ) == 0


def test_knowledge_client_requests_bounded_maintenance_contract(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"source_checks":2,"deadline_reviews":3,"source_revalidation_enabled":true}'

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    assert knowledge_client.maintain_factual_knowledge(source_check_limit=2, extension_days=30, deadline_limit=50) == 5
    assert captured["url"].endswith("/api/factual-knowledge/v1/maintenance")
    assert captured["payload"]["contract_version"] == 1
    assert captured["payload"]["deadline_limit"] == 50


def test_knowledge_client_maintenance_falls_back_when_disabled(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    assert knowledge_client.maintain_factual_knowledge() == 0



def test_knowledge_source_search_uses_versioned_loopback_contract(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    captured = {}

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({
                "contract_version": 1,
                "query": "SQLite",
                "results": [{
                    "chunk_id": 11,
                    "source_id": 4,
                    "title": "SQLite docs",
                    "url": "https://learn.microsoft.com/en-us/sql/",
                    "content": "A verified source-index excerpt.",
                    "retrieval": "sqlite_fts5",
                }],
            }).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    results = knowledge_client.search_knowledge("SQLite", limit=1)
    assert len(results) == 1
    assert results[0]["chunk_id"] == 11
    assert captured["url"] == "http://127.0.0.1:8123/api/knowledge/v1/sources/search"
    assert captured["payload"]["contract_version"] == 1
    assert captured["timeout"] == 4.0


def test_knowledge_source_search_degrades_to_empty_when_disabled_or_invalid(monkeypatch):
    from learning_module.infrastructure import knowledge_client

    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    assert knowledge_client.search_knowledge("SQLite") == []
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")

    class Response:
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return b'{"contract_version":9,"query":"SQLite","results":[]}'

    class Opener:
        def open(self, *_args, **_kwargs): return Response()

    monkeypatch.setattr(knowledge_client, "build_opener", lambda *_args: Opener())
    assert knowledge_client.search_knowledge("SQLite") == []
