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


def test_persist_reviewed_claims_requires_exact_source_quote_and_uses_knowledge_transaction(monkeypatch):
    from contextlib import contextmanager
    from hashlib import sha256
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    calls = []

    @contextmanager
    def connection():
        yield SimpleNamespace(execute=lambda *_args: None)

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", connection)
    monkeypatch.setattr(factual_routes.factual_knowledge, "create_claim", lambda *_args, **kwargs: 42)
    monkeypatch.setattr(factual_routes.factual_knowledge, "add_evidence", lambda _conn, knowledge_id, **kwargs: calls.append((knowledge_id, kwargs)))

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
    content = "The documented behavior is that SQLite commits a transaction atomically when the commit succeeds."
    quote = "SQLite commits a transaction atomically when the commit succeeds."
    response = TestClient(app).post("/api/factual-knowledge/v1/claims/persist-reviewed", json={
        "contract_version": 1,
        "topic": "SQLite transaction behavior",
        "environment_name": "sqlite",
        "environment_version": "3",
        "version_specificity": "explicit_topic_version",
        "reviewer": "review-model",
        "sources": [{"url": "https://sqlite.org/lang_transaction.html", "title": "Transactions", "content": content}],
        "claims": [{"claim": "SQLite commits transactions atomically.", "evidence_urls": ["https://sqlite.org/lang_transaction.html"], "evidence_quotes": [{"url": "https://sqlite.org/lang_transaction.html", "quote": quote}]}],
    })
    assert response.status_code == 200
    assert response.json() == {"contract_version": 1, "persisted_claim_count": 1}
    assert len(calls) == 1
    assert calls[0][0] == 42
    assert calls[0][1]["source_hash"] == sha256(content.encode("utf-8")).hexdigest()
    assert calls[0][1]["excerpt"] == quote


def test_persist_reviewed_claims_does_not_attach_unmatched_quotes(monkeypatch):
    from contextlib import contextmanager
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    calls = []

    @contextmanager
    def connection():
        yield SimpleNamespace(execute=lambda *_args: None)

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", connection)
    monkeypatch.setattr(factual_routes.factual_knowledge, "create_claim", lambda *_args, **kwargs: 7)
    monkeypatch.setattr(factual_routes.factual_knowledge, "add_evidence", lambda *_args, **kwargs: calls.append(kwargs))
    services = {
        "factual_source_checks": SimpleNamespace(), "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(), "sandbox_tasks": SimpleNamespace(), "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(), "get_settings": lambda: {}, "require_client": lambda: None,
    }
    app = FastAPI()
    app.include_router(create_factual_router(**services))
    response = TestClient(app).post("/api/factual-knowledge/v1/claims/persist-reviewed", json={
        "contract_version": 1, "topic": "SQLite", "environment_name": "sqlite", "environment_version": "3",
        "version_specificity": "explicit_topic_version", "sources": [{
            "url": "https://sqlite.org/lang_transaction.html", "content": "A sufficiently long source excerpt describing a documented SQLite transaction behavior.",
        }],
        "claims": [{"claim": "SQLite transaction claim", "evidence_urls": ["https://sqlite.org/lang_transaction.html"], "evidence_quotes": [{
            "url": "https://sqlite.org/lang_transaction.html", "quote": "This quote is not present in the supplied source text at all.",
        }]}],
    })
    assert response.status_code == 200
    assert response.json()["persisted_claim_count"] == 1
    assert calls == []


def test_factual_maintenance_endpoint_uses_knowledge_store_and_optional_fetch_port(monkeypatch):
    from contextlib import contextmanager
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    calls = []

    @contextmanager
    def connection():
        yield object()

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", connection)
    monkeypatch.setattr(factual_routes.factual_knowledge, "mark_due_claims_for_review", lambda _conn, *, limit: calls.append(("deadline", limit)) or 3)
    monkeypatch.setattr(factual_routes.factual_knowledge, "reverify_due_sources", lambda _conn, **kwargs: calls.append(("sources", kwargs)) or 2)
    services = {
        "factual_source_checks": SimpleNamespace(), "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(), "sandbox_tasks": SimpleNamespace(), "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(), "get_settings": lambda: {}, "require_client": lambda: None,
        "fetch_document_provider": lambda _url, **_kwargs: None,
    }
    app = FastAPI()
    app.include_router(create_factual_router(**services))
    response = TestClient(app).post("/api/factual-knowledge/v1/maintenance", json={
        "contract_version": 1, "source_check_limit": 2, "extension_days": 30, "deadline_limit": 50,
    })
    assert response.status_code == 200
    assert response.json() == {
        "contract_version": 1, "source_checks": 2, "deadline_reviews": 3,
        "source_revalidation_enabled": True,
    }
    assert calls[0][0] == "sources" and calls[1] == ("deadline", 50)


def test_factual_maintenance_skips_network_revalidation_when_port_is_disabled(monkeypatch):
    from contextlib import contextmanager
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    @contextmanager
    def connection():
        yield object()

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", connection)
    monkeypatch.setattr(factual_routes.factual_knowledge, "mark_due_claims_for_review", lambda *_args, **_kwargs: 1)
    monkeypatch.setattr(factual_routes.factual_knowledge, "reverify_due_sources", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("disabled fetch must not run")))
    services = {
        "factual_source_checks": SimpleNamespace(), "factual_verification_tasks": SimpleNamespace(),
        "sandbox_consent": SimpleNamespace(), "sandbox_tasks": SimpleNamespace(), "task_manager": SimpleNamespace(),
        "active_claim_ids_provider": lambda: set(), "get_settings": lambda: {}, "require_client": lambda: None,
    }
    app = FastAPI()
    app.include_router(create_factual_router(**services))
    response = TestClient(app).post("/api/factual-knowledge/v1/maintenance", json={"contract_version": 1})
    assert response.status_code == 200
    assert response.json()["source_checks"] == 0
    assert response.json()["deadline_reviews"] == 1
    assert response.json()["source_revalidation_enabled"] is False


def test_reviewed_claim_persistence_rolls_back_when_task_lease_expires_before_commit(monkeypatch):
    import sqlite3
    from contextlib import contextmanager
    from fastapi.testclient import TestClient
    from knowledge.api import factual_routes

    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.execute("CREATE TABLE writes (claim TEXT NOT NULL)")
    guard_calls = {"count": 0}

    @contextmanager
    def owned_connection():
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise

    class ExpiringLeaseContext:
        def __init__(self, _request):
            pass

        @contextmanager
        def mutation_guard(self, *, expected_task_type, expected_payload):
            assert expected_task_type == "learning.generate"
            assert expected_payload == {"job_id": 9}
            guard_calls["count"] += 1
            yield
            guard_calls["count"] += 1
            raise factual_routes.KnowledgeTaskInterrupted("lease expired")

    monkeypatch.setattr(factual_routes.knowledge_repository, "connection", owned_connection)
    monkeypatch.setattr(factual_routes, "RemoteTaskContext", ExpiringLeaseContext)
    monkeypatch.setattr(
        factual_routes.factual_knowledge,
        "create_claim",
        lambda conn, claim, **_kwargs: conn.execute("INSERT INTO writes(claim) VALUES (?)", (claim,)).lastrowid,
    )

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
    response = TestClient(app).post("/api/factual-knowledge/v1/claims/persist-reviewed", json={
        "contract_version": 1,
        "topic": "SQLite transactions",
        "environment_name": "sqlite",
        "environment_version": "3",
        "version_specificity": "explicit_topic_version",
        "sources": [{
            "url": "https://sqlite.org/lang_transaction.html",
            "content": "A sufficiently long source excerpt describing SQLite transaction behavior.",
        }],
        "claims": [{"claim": "SQLite transactions are atomic."}],
        "task": {
            "task_id": 17,
            "worker_id": "worker-a",
            "lease_epoch": 4,
            "expected_task_type": "learning.generate",
            "expected_payload": {"job_id": 9},
        },
    })
    assert response.status_code == 409, response.text
    assert guard_calls["count"] == 2
    assert connection.execute("SELECT COUNT(*) FROM writes").fetchone()[0] == 0
    connection.close()


def test_remote_knowledge_task_context_validates_exact_task_runtime_lease(monkeypatch):
    from knowledge.api import task_execution

    request = task_execution.KnowledgeTaskExecutionRequest(
        contract_version=1,
        task_type="learning.generate",
        task_id=17,
        worker_id="worker-a",
        lease_epoch=4,
        payload={"job_id": 9},
    )
    context = task_execution.RemoteTaskContext(request)
    monkeypatch.setattr(task_execution.task_runtime_client, "get_task", lambda _task_id: {
        "status": "running",
        "worker_id": "worker-a",
        "lease_epoch": 4,
        "task_type": "learning.generate",
        "payload": {"job_id": 9},
    })
    assert context.assert_current(
        expected_task_type="learning.generate",
        expected_payload={"job_id": 9},
    )["status"] == "running"

    monkeypatch.setattr(task_execution.task_runtime_client, "get_task", lambda _task_id: {
        "status": "running",
        "worker_id": "worker-a",
        "lease_epoch": 5,
        "task_type": "learning.generate",
        "payload": {"job_id": 9},
    })
    import pytest
    with pytest.raises(task_execution.KnowledgeTaskInterrupted):
        context.assert_current(
            expected_task_type="learning.generate",
            expected_payload={"job_id": 9},
        )
