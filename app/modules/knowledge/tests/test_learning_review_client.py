import json

import pytest

from knowledge.infrastructure.learning_review_client import (
    LearningReviewUnavailable,
    list_reviewers,
    run_reviewer,
)


def test_knowledge_learning_client_fails_closed_when_dependency_is_disabled(monkeypatch):
    monkeypatch.delenv("LEARNING_API_BASE_URL", raising=False)
    assert list_reviewers() == []
    with pytest.raises(LearningReviewUnavailable):
        run_reviewer({"reviewer_id": "reviewer"}, "prompt", system_prompt="system")


def test_knowledge_learning_client_uses_versioned_loopback_contract(monkeypatch):
    from knowledge.infrastructure import learning_review_client

    monkeypatch.setenv("LEARNING_API_BASE_URL", "http://127.0.0.1:8124")
    calls = []

    class Response:
        def __init__(self, body): self.body = body
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return json.dumps(self.body).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            calls.append((request.get_method(), request.full_url, timeout))
            if request.get_method() == "GET":
                return Response({"contract_version": 1, "reviewers": [{
                    "reviewer_id": "ollama:model@digest", "model_id": "model@digest",
                    "digest": "digest", "provider_id": "ollama", "model": "model", "kind": "ollama",
                }]})
            return Response({"contract_version": 1, "result": {
                "content": "review", "model": "model", "provider_id": "ollama",
                "digest": "digest", "model_id": "model@digest", "reviewer_id": "ollama:model@digest",
                "usage": None, "system_fingerprint": None,
            }})

    monkeypatch.setattr(learning_review_client, "build_opener", lambda *_args: Opener())
    reviewers = list_reviewers()
    result = run_reviewer(reviewers[0], "prompt", system_prompt="system")
    assert result["content"] == "review"
    assert calls[0][1].endswith("/api/learning/v1/reviewers")
    assert calls[1][1].endswith("/api/learning/v1/reviewers/run")
    assert calls[1][0] == "POST"
