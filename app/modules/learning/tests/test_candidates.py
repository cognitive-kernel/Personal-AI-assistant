from __future__ import annotations

import hashlib
import json

from learning_module.application.candidates import (
    capture_chat_answer,
    list_chat_candidates,
    relevant_chat_candidates,
)


def test_chat_candidate_capture_is_private_idempotent_and_unverified(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    first = capture_chat_answer(
        conversation_id=1, message_id=2, user_message_id=1, task_id=None,
        user_query="Explain module isolation", answer="A module owns its own implementation.",
        created_at="2026-12-03T10:00:00Z",
    )
    second = capture_chat_answer(
        conversation_id=1, message_id=2, user_message_id=1, task_id=None,
        user_query="Explain module isolation", answer="A module owns its own implementation.",
        created_at="2026-12-03T10:00:00Z",
    )
    assert first["id"] == second["id"]
    assert first["status"] == "unverified"
    assert first["content_sha256"] == hashlib.sha256(first["content"].encode()).hexdigest()
    assert len(list_chat_candidates()) == 1
    page = relevant_chat_candidates("module isolation")
    assert page["included_count"] == 1
    assert page["items"][0]["status"] == "unverified"


def test_candidate_capture_does_not_store_credential_bearing_content(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    result = capture_chat_answer(
        conversation_id=1, message_id=2, user_message_id=1, task_id=None,
        user_query="Here is my api_key=abcdef123456", answer="secret text",
        created_at="2026-12-03T10:00:00Z",
    )
    assert result is None
    assert list_chat_candidates() == []
