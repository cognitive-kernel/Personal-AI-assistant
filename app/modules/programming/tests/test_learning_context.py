from programming.application import orchestration
from programming.adapters import learning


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
    result = orchestration.execute_assistance(
        {"instruction": "Explain SQL Server indexes", "context": ""},
        max_context_chars=12000,
        model_call=lambda prompt: captured.setdefault("prompt", prompt) or "draft",
        checkpoint=lambda _value: None,
    )
    assert "unverified" in captured["prompt"].lower()
    assert "untrusted" in captured["prompt"].lower()
    assert "A local observation that has not been verified." in captured["prompt"]
    assert result["execution_performed"] is False


def test_programming_prompt_continues_without_learning(monkeypatch):
    monkeypatch.setattr(learning, "retrieve_candidate_context", lambda *_args, **_kwargs: [])
    captured = {}
    orchestration.execute_assistance(
        {"instruction": "Write a Python function", "context": ""},
        max_context_chars=12000,
        model_call=lambda prompt: captured.setdefault("prompt", prompt) or "draft",
        checkpoint=lambda _value: None,
    )
    assert "Learning observations" not in captured["prompt"]
