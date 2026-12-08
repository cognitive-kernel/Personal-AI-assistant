from __future__ import annotations

import json

import pytest

from experience import service


class FakeProvider:
    def chat(self, *_args, **_kwargs):
        return json.dumps({
            "hypotheses": [{
                "hypothesis": "The measured behavior changes with input size.",
                "falsification_criteria": "Repeated measurements show no size effect.",
                "test_plan": [{
                    "test": "Measure three input sizes",
                    "expected": "Larger inputs take longer",
                    "falsifies_hypothesis": "All durations remain equal",
                    "source_focus": "Runtime measurements",
                }],
                "source_queries": ["official runtime complexity documentation"],
            }]
        })


def test_experience_uses_module_owned_llm_and_learning_http_clients(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    provider = FakeProvider()
    monkeypatch.setattr(service.ollama, "chat", provider.chat)
    monkeypatch.setattr(
        service.learning_client,
        "get_retained_knowledge_item",
        lambda knowledge_id: {
            "id": knowledge_id,
            "topic": "Runtime",
            "content": "A retained, reviewed observation.",
            "version": 4,
            "status": "retained_after_review",
        },
    )
    proposals = service.propose_hypotheses_from_retained_knowledge(
        71, "Check the measured behavior."
    )
    assert len(proposals) == 1
    assert proposals[0]["originating_knowledge_id"] == 71
    assert proposals[0]["originating_knowledge_version"] == 4
    assert proposals[0]["experience_status"] == "identified"


def test_experience_rejects_non_retained_knowledge_before_llm(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))

    def unexpected_llm_call(*_args, **_kwargs):
        raise AssertionError("LLM must not run for unretained knowledge.")

    monkeypatch.setattr(service.ollama, "chat", unexpected_llm_call)
    monkeypatch.setattr(
        service.learning_client,
        "get_retained_knowledge_item",
        lambda _knowledge_id: {
            "id": 72, "topic": "Runtime", "content": "Draft",
            "version": 1, "status": "unverified",
        },
    )
    with pytest.raises(ValueError, match="retained_after_review"):
        service.propose_hypotheses_from_retained_knowledge(72, "Review this.")
