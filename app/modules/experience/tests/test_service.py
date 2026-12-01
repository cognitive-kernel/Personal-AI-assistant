from __future__ import annotations

import json

import pytest

from app.modules.experience import service


class FakeProvider:
    class OllamaError(RuntimeError):
        pass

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

    def embed(self, _texts, *, model):
        return []


def test_experience_uses_injected_retained_knowledge_protocol(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    service.configure_runtime(
        ollama_provider=FakeProvider(),
        settings_provider=lambda: {},
        retained_knowledge_provider=lambda knowledge_id: {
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
    service.configure_runtime(
        ollama_provider=FakeProvider(),
        retained_knowledge_provider=lambda _knowledge_id: {
            "id": 72, "topic": "Runtime", "content": "Draft",
            "version": 1, "status": "unverified",
        },
    )
    with pytest.raises(ValueError, match="retained_after_review"):
        service.propose_hypotheses_from_retained_knowledge(72, "Review this.")
