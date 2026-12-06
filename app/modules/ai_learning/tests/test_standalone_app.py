from __future__ import annotations

from fastapi.testclient import TestClient

from ai_learning.api.app import create_app
from ai_learning.api.security import require_loopback_client


def test_standalone_app_serves_module_api_ui_and_private_database(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_LEARNING_DB_PATH", str(tmp_path / "ai-learning.sqlite3"))
    monkeypatch.setenv("AI_LEARNING_ENABLED", "1")
    app = create_app()
    app.dependency_overrides[require_loopback_client] = lambda: None

    with TestClient(app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {
            "module": "ai_learning",
            "status": "ok",
            "contract_version": 1,
        }

        status = client.get("/api/ai-learning/status")
        assert status.status_code == 200
        assert status.json()["enabled"] is True

        dashboard = client.get("/ai-learning")
        assert dashboard.status_code == 200
        assert "<html" in dashboard.text.casefold()

        script = client.get("/ai-learning-assets/app.js")
        assert script.status_code == 200
        assert "javascript" in script.headers["content-type"]

    assert (tmp_path / "ai-learning.sqlite3").is_file()
