from __future__ import annotations

import pytest

import hashlib
import sqlite3

from chat import configure
from chat import audit, feedback, history, hooks


def test_chat_module_runs_without_host_packages(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "portable-chat.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "portable-audit.sqlite3"))
    configure()
    hooks.configure_candidate_sink(None)

    conversation = history.create_conversation()
    user = history.append_user_message(conversation["id"], "standalone question")
    answer = history.append_assistant_message(conversation["id"], "standalone answer")
    rating = feedback.set_message_feedback(conversation["id"], answer["id"], 1)
    audit_id = audit.record_research_run(
        question="private question",
        answer="private answer",
        sources=[{"url": "https://example.org/source", "title": "Source", "content": "excerpt"}],
        review_status="passed_model_assisted",
        review={"passed": True, "claims": [{"verdict": "supported"}]},
        duration_ms=25,
    )

    assert history.get_conversation(conversation["id"])["id"] == conversation["id"]
    assert history.list_messages(conversation["id"])[1]["feedback_rating"] == 1
    assert rating["rating"] == 1
    assert audit_id > 0
    assert user["content"] == "standalone question"
    audit_db = sqlite3.connect(tmp_path / "portable-audit.sqlite3")
    try:
        row = audit_db.execute(
            "SELECT query_sha256, answer_sha256, sources_json FROM chat_research_runs WHERE id=?",
            (audit_id,),
        ).fetchone()
    finally:
        audit_db.close()
    assert row[0] == hashlib.sha256(b"private question").hexdigest()
    assert row[1] == hashlib.sha256(b"private answer").hexdigest()
    source_metadata = __import__("json").loads(row[2])
    assert source_metadata[0]["excerpt_chars"] == len("excerpt")
    assert "content" not in source_metadata[0]


def test_chat_module_connection_factories_are_injectable(tmp_path):
    import sqlite3
    from contextlib import contextmanager

    database = tmp_path / "host.sqlite3"

    @contextmanager
    def host_connection():
        connection = sqlite3.connect(database)
        connection.row_factory = sqlite3.Row
        try:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS chat_conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    task_id INTEGER UNIQUE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS chat_message_feedback (
                    message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
                    rating INTEGER NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
            """)
            yield connection
            connection.commit()
        finally:
            connection.close()

    configure(settings_connection_factory=host_connection)
    conversation = history.create_conversation()
    assert conversation["id"] == 1
    configure()


def test_task_fencing_uses_injected_protocol_without_attaching_task_database(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "chat.sqlite3"))
    configure()

    class TaskContext:
        def __init__(self):
            self.calls = []

        def assert_current(self, *, expected_task_type, expected_payload):
            self.calls.append((expected_task_type, expected_payload))

    conversation = history.create_conversation()
    context = TaskContext()
    message = history.append_assistant_message(
        conversation["id"], "fenced answer", task_id=91,
        task_context=context, expected_task_type="research",
        expected_payload={"query": "example"},
    )
    assert message["task_id"] == 91
    assert context.calls == [("research", {"query": "example"})]


def test_candidate_staging_uses_versioned_immutable_event_contract():
    received = []
    hooks.configure_candidate_sink(received.append)
    try:
        conversation = history.create_conversation()
        user = history.append_user_message(conversation["id"], "versioned event question")
        answer = history.append_assistant_message(conversation["id"], "versioned event answer")
        event = received[-1]
        assert event.version == 1
        assert event.conversation_id == conversation["id"]
        assert event.message_id == answer["id"]
        assert event.user_message_id == user["id"]
        assert event.user_query == "versioned event question"
        assert event.answer == "versioned event answer"
        with pytest.raises((AttributeError, TypeError)):
            event.version = 2
    finally:
        hooks.configure_candidate_sink(None)


def test_candidate_staging_rejects_unknown_payload_fields():
    with pytest.raises(ValueError, match="fields do not match version 1"):
        hooks.CandidateStagingEvent.from_payload({
            "conversation_id": 1, "message_id": 2, "user_message_id": 3,
            "task_id": None, "user_query": "question", "answer": "answer",
            "created_at": "now", "unexpected": True,
        })


def test_public_hooks_export_is_the_domain_event_module():
    from chat import hooks as public_hooks
    from chat.domain import hooks as domain_hooks

    assert public_hooks is domain_hooks
    assert callable(public_hooks.configure_candidate_sink)
    assert callable(public_hooks.capture_candidate)
