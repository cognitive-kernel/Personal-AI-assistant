from programming.application import orchestration
from programming.adapters import learning


def _mock_model(monkeypatch, captured):
    def fake_chat(_client, prompt, *, system_prompt):
        captured["prompt"] = prompt
        captured["system_prompt"] = system_prompt
        return "draft"

    monkeypatch.setattr(orchestration.LLMRuntimeClient, "chat", fake_chat)
    monkeypatch.setattr(orchestration.repository, "record_run", lambda _metadata: 1)


def test_programming_prompt_labels_learning_context_as_unverified(monkeypatch):
    monkeypatch.setattr(
        learning, "retrieve_candidate_context",
        lambda *_args, **_kwargs: [{
            "candidate_id": 7,
            "topic_hint": "SQL Server",
            "content": "A local observation that has not been verified.",
            "content_sha256": "a" * 64,
            "status": "unverified",
        }],
    )
    captured = {}
    _mock_model(monkeypatch, captured)
    result = orchestration.execute_assistance(
        {"instruction": "Explain SQL Server indexes", "context": ""},
        max_context_chars=12000,
    )
    assert "unverified" in captured["prompt"].lower()
    assert "untrusted" in captured["prompt"].lower()
    assert "A local observation that has not been verified." in captured["prompt"]
    assert result["execution_performed"] is False


def test_programming_prompt_continues_without_learning(monkeypatch):
    monkeypatch.setattr(learning, "retrieve_candidate_context", lambda *_args, **_kwargs: [])
    captured = {}
    _mock_model(monkeypatch, captured)
    orchestration.execute_assistance(
        {"instruction": "Write a Python function", "context": ""},
        max_context_chars=12000,
    )
    assert "Learning observations" not in captured["prompt"]
