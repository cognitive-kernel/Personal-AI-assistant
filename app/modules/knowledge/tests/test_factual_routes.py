from types import SimpleNamespace

from fastapi import FastAPI

from knowledge.api.factual_routes import create_factual_router


def test_factual_verification_router_uses_injected_host_ports():
    services = {
        "factual_source_checks": SimpleNamespace(),
        "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(),
        "sandbox_tasks": SimpleNamespace(),
        "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(),
        "get_settings": lambda: {},
        "require_client": lambda: None,
    }
    router = create_factual_router(**services)
    app = FastAPI()
    app.include_router(router)
    paths = set(app.openapi()["paths"])
    assert "/api/factual-knowledge/test-history" in paths
    assert "/api/factual-knowledge/review-queue" in paths
    assert "/api/factual-knowledge/{knowledge_id}/approve-source" in paths
    assert "/api/factual-knowledge/{knowledge_id}/reject-source" in paths



def test_claim_review_endpoint_exposes_versioned_injected_service():
    from fastapi.testclient import TestClient

    services = {
        "factual_source_checks": SimpleNamespace(),
        "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(),
        "sandbox_tasks": SimpleNamespace(),
        "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(),
        "get_settings": lambda: {},
        "require_client": lambda: None,
        "claim_review_service": lambda question, answer, sources, *, model_override=None: {
            "passed": True, "overall": "supported", "claims": [],
            "model_override": model_override,
        },
    }
    app = FastAPI()
    app.include_router(create_factual_router(**services))
    response = TestClient(app).post("/api/factual-knowledge/v1/claim-review", json={
        "contract_version": 1,
        "question": "What does this source say?",
        "answer": "A concise answer.",
        "sources": [{
            "url": "https://docs.example.org/guide",
            "title": "Guide",
            "content": "A source excerpt that is long enough to be considered usable evidence.",
        }],
        "model_override": "review-model",
    })
    assert response.status_code == 200
    assert response.json()["contract_version"] == 1
    assert response.json()["result"]["passed"] is True
    assert response.json()["result"]["model_override"] == "review-model"



def test_factual_retrieval_endpoint_returns_bounded_verified_context(monkeypatch):
    from contextlib import contextmanager
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    claim = {
        "id": 7,
        "claim": "Python lists preserve order and support indexed updates.",
        "evidence_level": "L2_tested",
        "environment_name": "python",
        "environment_version": "3.12",
        "evidence": [{
            "source_ref": "https://docs.python.org/3/library/stdtypes.html",
            "source_hash": "a" * 64,
            "excerpt": "Lists are mutable sequences and preserve insertion order.",
        }],
        "passing_tests": [{
            "test_name": "list-order-regression",
            "environment_name": "python",
            "environment_version": "3.12",
            "result_summary": "Ordering and indexed assignment behaved as expected.",
        }],
    }

    @contextmanager
    def connection():
        yield object()

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", connection)
    monkeypatch.setattr(factual_routes.factual_knowledge, "search_retrievable_claims", lambda *_args, **_kwargs: [claim])
    monkeypatch.setattr(factual_routes.factual_knowledge, "list_retrievable_claims", lambda *_args, **_kwargs: [claim])
    monkeypatch.setattr(factual_routes.factual_knowledge, "traverse_knowledge_relations", lambda *_args, **_kwargs: [])

    services = {
        "factual_source_checks": SimpleNamespace(),
        "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(),
        "sandbox_tasks": SimpleNamespace(),
        "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(),
        "get_settings": lambda: {},
        "require_client": lambda: None,
    }
    app = FastAPI()
    app.include_router(create_factual_router(**services))
    response = TestClient(app).post("/api/factual-knowledge/v1/retrieval", json={
        "contract_version": 1,
        "query": "Python list order and updates",
        "domain": "python",
        "environment_name": "python",
        "environment_version": "3.12",
    })
    assert response.status_code == 200
    assert response.json()["contract_version"] == 1
    assert response.json()["items"][0]["id"] == 7
    assert response.json()["items"][0]["sources"][0]["url"].startswith("https://")
