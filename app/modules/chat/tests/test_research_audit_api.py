from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.chat.api.routes import router
from app.modules.chat.application import audit
from app.modules.chat.infrastructure import database


def _client():
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def _payload():
    return {
        "contract_version": 1,
        "question": "How does a transaction commit work?",
        "answer": "A transaction commit makes the changes durable.",
        "sources": [{"url": "https://docs.python.org/", "title": "Python docs"}],
        "review_status": "passed_model_assisted",
        "review": {"status": "verified", "reviewed_count": 1},
        "memory": {"used": False},
        "duration_ms": 125,
    }


def test_research_audit_contract_stores_privacy_preserving_metadata(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    response = _client().post(
        "/api/chat/v1/research-audit",
        headers={"X-Contract-Version": "1"},
        json=_payload(),
    )
    assert response.status_code == 201
    assert response.json()["contract_version"] == 1
    assert isinstance(response.json()["id"], int)
    metadata = audit.get_research_run_metadata(_payload()["question"])
    assert metadata is not None
    assert metadata["source_count"] == 1
    with database.connection() as connection:
        row = connection.execute("SELECT * FROM chat_research_runs WHERE id=?", (response.json()["id"],)).fetchone()
    assert _payload()["question"] not in str(dict(row))
    assert _payload()["answer"] not in str(dict(row))


def test_research_audit_requires_version_and_optional_bearer_token(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    monkeypatch.setenv("CHAT_API_TOKEN", "module-token")
    client = _client()
    assert client.post("/api/chat/v1/research-audit", json=_payload()).status_code == 426
    assert client.post(
        "/api/chat/v1/research-audit",
        headers={"X-Contract-Version": "1"}, json=_payload(),
    ).status_code == 401
    assert client.post(
        "/api/chat/v1/research-audit",
        headers={"X-Contract-Version": "1", "Authorization": "Bearer module-token"},
        json=_payload(),
    ).status_code == 201


def test_research_audit_rejects_unknown_fields():
    payload = _payload()
    payload["unexpected"] = True
    response = _client().post(
        "/api/chat/v1/research-audit",
        headers={"X-Contract-Version": "1"}, json=payload,
    )
    assert response.status_code == 422
