import json

import pytest

from learning_module.infrastructure import reviewer_client


def test_reviewer_client_uses_versioned_list_and_run_contract(monkeypatch):
    monkeypatch.setenv("LEARNING_API_BASE_URL", "http://127.0.0.1:8128")
    reviewer = {
        "reviewer_id": "ollama:model-a:digest-a",
        "model_id": "model-a",
        "digest": "digest-a",
        "provider_id": "ollama",
        "model": "model-a",
        "kind": "local",
    }
    result = {
        "content": '{"verdict":"supports","rationale":"Direct evidence supports this relation."}',
        "model": "model-a",
        "provider_id": "ollama",
        "digest": "digest-a",
        "model_id": "model-a",
        "reviewer_id": reviewer["reviewer_id"],
        "usage": None,
        "system_fingerprint": None,
    }
    calls = []

    class Response:
        def __init__(self, value): self.value = value
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return json.dumps(self.value).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            calls.append((request.get_method(), request.full_url, timeout))
            if request.get_method() == "GET":
                return Response({"contract_version": 1, "reviewers": [reviewer]})
            return Response({"contract_version": 1, "result": result})

    monkeypatch.setattr(reviewer_client, "build_opener", lambda *_args: Opener())
    assert reviewer_client.list_reviewers() == [reviewer]
    assert reviewer_client.run_reviewer(
        reviewer["reviewer_id"], "review this", system_prompt="be conservative"
    )["digest"] == "digest-a"
    assert calls[0][0] == "GET"
    assert calls[0][1].endswith("/api/learning/v1/reviewers")
    assert calls[1][0] == "POST"
    assert calls[1][1].endswith("/api/learning/v1/reviewers/run")


def test_reviewer_client_fails_closed_for_non_loopback_endpoint(monkeypatch):
    monkeypatch.setenv("LEARNING_API_BASE_URL", "http://10.10.0.8:8128")
    assert reviewer_client.list_reviewers() == []
    with pytest.raises(reviewer_client.ReviewerUnavailable):
        reviewer_client.run_reviewer("reviewer", "prompt", system_prompt="system")
