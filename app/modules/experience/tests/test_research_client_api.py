from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.experience.api.routes import router, experience_v1_router
from app.modules.experience.application import service, consent


def _client():
    app = FastAPI()
    app.include_router(router)
    app.include_router(experience_v1_router)
    return TestClient(app)


def test_v1_experience_search_and_failure_search_require_version(monkeypatch):
    monkeypatch.setattr(service, "search_relevant_experiences", lambda query, limit=3: [{"id": 1, "topic": query}])
    monkeypatch.setattr(service, "search_relevant_failures", lambda query, limit=3: [{"id": 2, "topic": query}])
    client = _client()
    assert client.get("/api/experience/v1/experiences/search?query=python").status_code == 426
    headers = {"X-Contract-Version": "1"}
    response = client.get("/api/experience/v1/experiences/search?query=python", headers=headers)
    assert response.status_code == 200
    assert response.json()["verified"][0]["id"] == 1
    failure = client.get("/api/experience/v1/failures/search?query=python", headers=headers)
    assert failure.status_code == 200
    assert failure.json()["contract_version"] == 1


def test_v1_experience_consent_and_optional_auth(monkeypatch):
    monkeypatch.setattr(consent, "get_consent", lambda: {"enabled": True})
    monkeypatch.setenv("EXPERIENCE_API_TOKEN", "experience-token")
    client = _client()
    assert client.get("/api/experience/v1/consent", headers={"X-Contract-Version": "1"}).status_code == 401
    response = client.get(
        "/api/experience/v1/consent",
        headers={"X-Contract-Version": "1", "Authorization": "Bearer experience-token"},
    )
    assert response.status_code == 200
    assert response.json()["consent"]["enabled"] is True
