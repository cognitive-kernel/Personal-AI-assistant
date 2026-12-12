from __future__ import annotations

import pytest

import hashlib
import sqlite3

from chat import configure
from chat import audit, feedback, history, hooks
from chat.application import history as history_application


def test_chat_module_runs_without_host_packages(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "portable-chat.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "portable-audit.sqlite3"))
    configure()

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


def test_chat_module_uses_only_its_private_database(tmp_path, monkeypatch):
    import inspect

    database_path = tmp_path / "module-owned.sqlite3"
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(database_path))
    monkeypatch.delenv("CHAT_LEGACY_DB_PATH", raising=False)
    configure()
    assert database_path.is_file()
    with sqlite3.connect(database_path) as connection:
        assert connection.execute(
            "SELECT version FROM chat_module_migrations ORDER BY version"
        ).fetchall() == [(1,), (2,)]
    conversation = history.create_conversation()
    assert conversation["id"] == 1
    assert (tmp_path / "module-owned.sqlite3").is_file()
    assert "settings_connection_factory" not in inspect.signature(configure).parameters


def test_chat_history_has_no_in_process_task_runtime_port():
    import inspect

    assert "task_context" not in inspect.signature(history.append_assistant_message).parameters


def test_candidate_staging_uses_versioned_immutable_event_contract(monkeypatch):
    received = []
    monkeypatch.setattr(history_application, "stage_candidate", lambda event: received.append(event) or True)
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
    assert public_hooks.CandidateStagingEvent is domain_hooks.CandidateStagingEvent
