from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest

from chat.api.routes import router
from chat.application import audit
from chat.infrastructure import database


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


def test_chat_module_owns_legacy_learning_audit_transfer(tmp_path, monkeypatch):
    import sqlite3
    from chat import import_legacy_research_audit_database
    from chat.infrastructure import database

    source = tmp_path / "legacy-learning.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    with sqlite3.connect(source) as connection:
        connection.execute("""CREATE TABLE chat_research_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query_sha256 TEXT NOT NULL, answer_sha256 TEXT NOT NULL, route TEXT NOT NULL,
            source_count INTEGER NOT NULL, sources_json TEXT NOT NULL,
            review_status TEXT NOT NULL, review_summary_json TEXT,
            memory_refs_json TEXT NOT NULL, duration_ms INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")
        connection.execute(
            """INSERT INTO chat_research_runs VALUES
            (8, ?, ?, 'technical_research', 0, '[]', 'no_sources', '{}', '[]', 10, '2026-01-03T10:00:00Z')""",
            ("a" * 64, "b" * 64),
        )
        connection.execute("UPDATE sqlite_sequence SET seq=12 WHERE name='chat_research_runs'")

    assert import_legacy_research_audit_database(str(source)) == 1
    assert import_legacy_research_audit_database(str(source)) == 1
    with database.connection() as connection:
        row = connection.execute(
            "SELECT id,query_sha256,answer_sha256 FROM chat_research_runs"
        ).fetchone()
        sequence = connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
        ).fetchone()[0]
    assert tuple(row) == (8, "a" * 64, "b" * 64)
    assert sequence == 12
    with sqlite3.connect(source) as connection:
        assert connection.execute("SELECT id FROM chat_research_runs").fetchall() == [(8,)]


def test_chat_module_rejects_unknown_legacy_audit_schema_without_writing(tmp_path, monkeypatch):
    import sqlite3
    from chat import import_legacy_research_audit_database

    source = tmp_path / "unknown-learning.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE chat_research_runs(id INTEGER PRIMARY KEY, private TEXT)")
    with pytest.raises(ValueError, match="schema is not recognized"):
        import_legacy_research_audit_database(str(source))
    assert not (tmp_path / "chat-audit.sqlite3").exists()
