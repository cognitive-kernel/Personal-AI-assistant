from __future__ import annotations

import hashlib

import pytest

from research import task_contracts


def test_payload_validation_normalizes_history_and_rejects_extra_fields():
    message, history = task_contracts.validate_payload({
        "message": "  investigate this  ",
        "history": [{"role": "user", "content": "earlier"}],
    })
    assert message == "  investigate this  "
    assert history == [{"role": "user", "content": "earlier"}]
    with pytest.raises(ValueError, match="unsupported fields"):
        task_contracts.validate_payload({"message": "hello", "shell": "no"})


@pytest.mark.parametrize("conversation_id", [True, 0, -1, "7"])
def test_task_rejects_invalid_conversation_identity(conversation_id):
    with pytest.raises(ValueError, match="positive integer"):
        task_contracts.run_research_task(
            {"message": "hello", "conversation_id": conversation_id},
            checkpoint=lambda _value: None,
            answer=lambda *_args, **_kwargs: "answer",
        )


def test_task_uses_injected_capabilities_and_never_checkpoints_raw_prompt():
    checkpoints = []
    calls = []
    payload = {"message": "private user text", "history": []}

    def answer(message, history, *, checkpoint):
        calls.append((message, history))
        checkpoint({"phase": "sources_loaded", "source_count": 2, "private": "discard"})
        return "source-backed response"

    result = task_contracts.run_research_task(
        payload,
        checkpoint=checkpoints.append,
        answer=answer,
    )

    assert result == {
        "reply": "source-backed response",
        "message_sha256": hashlib.sha256(b"private user text").hexdigest(),
    }
    assert calls == [("private user text", [])]
    assert checkpoints[0]["phase"] == "research_task_started"
    assert checkpoints[1] == {
        "phase": "sources_loaded",
        "message_sha256": result["message_sha256"],
        "source_count": 2,
    }
    assert checkpoints[-1]["phase"] == "research_task_completed"
    assert all("private user text" not in repr(item) for item in checkpoints)


def test_task_persists_only_when_conversation_and_callback_are_supplied():
    persisted = []
    result = task_contracts.run_research_task(
        {"message": "hello", "conversation_id": 9},
        checkpoint=lambda _value: None,
        answer=lambda *_args, **_kwargs: "answer",
        persist_reply=lambda conversation_id, reply, payload: persisted.append(
            (conversation_id, reply, payload)
        ),
    )
    assert result["reply"] == "answer"
    assert persisted[0][0:2] == (9, "answer")


def test_task_rejects_empty_executor_response():
    with pytest.raises(ValueError, match="empty response"):
        task_contracts.run_research_task(
            {"message": "hello"},
            checkpoint=lambda _value: None,
            answer=lambda *_args, **_kwargs: " ",
        )
