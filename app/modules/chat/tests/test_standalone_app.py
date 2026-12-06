from __future__ import annotations

from fastapi.testclient import TestClient

from chat.api.app import create_app


def test_standalone_chat_app_serves_its_owned_ui_and_versioned_api(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "chat.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "chat-audit.sqlite3"))
    monkeypatch.delenv("CHAT_LEARNING_API_ENABLED", raising=False)
    monkeypatch.delenv("CHAT_LEARNING_API_BASE_URL", raising=False)

    with TestClient(create_app()) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert 'id="chat-module-root"' in page.text
        assert "/api/chat/v1/ui.js" in page.text

        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {
            "module": "chat",
            "status": "ok",
            "contract_version": 1,
        }

        listed = client.get(
            "/api/chat/v1/conversations",
            headers={"X-Contract-Version": "1"},
        )
        assert listed.status_code == 200
        assert listed.json()["contract_version"] == 1

        created = client.post(
            "/api/chat/v1/conversations",
            headers={"X-Contract-Version": "1"},
        )
        assert created.status_code == 201
        assert created.json()["contract_version"] == 1
        assert created.json()["conversation"]["id"] > 0

    assert (tmp_path / "chat.sqlite3").is_file()
