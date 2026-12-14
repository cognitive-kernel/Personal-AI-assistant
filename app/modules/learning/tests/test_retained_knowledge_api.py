from fastapi import FastAPI
from fastapi.testclient import TestClient

from learning.api.candidates import create_router


def test_retained_knowledge_endpoint_uses_versioned_provider_contract():
    app = FastAPI()
    app.include_router(create_router(
        require_client=lambda: None,
        token_provider=lambda: "test-token",
        retained_knowledge_provider=lambda knowledge_id: {
            "id": knowledge_id, "topic": "SQLite transactions", "content": "A retained knowledge record.",
            "version": 2, "status": "retained",
        },
    ))
    response = TestClient(app).get(
        "/api/learning/v1/retained-knowledge/7",
        headers={"X-Contract-Version": "1", "Authorization": "Bearer test-token"},
    )
    assert response.status_code == 200
    assert response.json()["contract_version"] == 1
    assert response.json()["item"]["id"] == 7


def test_retained_knowledge_endpoint_degrades_when_provider_is_disabled():
    app = FastAPI()
    app.include_router(create_router(require_client=lambda: None))
    response = TestClient(app).get(
        "/api/learning/v1/retained-knowledge/7",
        headers={"X-Contract-Version": "1"},
    )
    assert response.status_code == 503
