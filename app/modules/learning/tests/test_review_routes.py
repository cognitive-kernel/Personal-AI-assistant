from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from learning_module.api.review_routes import create_review_router


def test_learning_review_router_exposes_versioned_reviewer_contract():
    adapters = SimpleNamespace(
        list_reviewers=lambda _settings, _models: [{
            "reviewer_id": "ollama:model@digest",
            "model_id": "model@digest",
            "digest": "digest",
            "provider_id": "ollama",
            "model": "model",
            "kind": "ollama",
            "api_key_env": "must-not-leak",
        }],
        run_reviewer=lambda reviewer, prompt, *, system_prompt: {
            "content": "review result",
            "model": reviewer["model"],
            "provider_id": reviewer["provider_id"],
            "digest": reviewer["digest"],
            "model_id": reviewer["model_id"],
            "reviewer_id": reviewer["reviewer_id"],
            "usage": {"prompt_tokens": 10},
        },
    )
    app = FastAPI()
    app.include_router(create_review_router(
        review_adapters=adapters,
        get_settings=lambda: {},
        list_models=lambda: [],
        require_client=lambda: None,
    ))
    client = TestClient(app)
    listed = client.get("/api/learning/v1/reviewers")
    assert listed.status_code == 200
    assert "api_key_env" not in listed.json()["reviewers"][0]
    result = client.post("/api/learning/v1/reviewers/run", json={
        "contract_version": 1,
        "reviewer_id": "ollama:model@digest",
        "prompt": "{}",
        "system_prompt": "Review safely.",
    })
    assert result.status_code == 200
    assert result.json()["result"]["content"] == "review result"
