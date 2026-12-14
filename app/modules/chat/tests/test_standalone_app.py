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
        conversation_id = created.json()["conversation"]["id"]
        assert conversation_id > 0

        user_message = client.post(
            f"/api/chat/v1/conversations/{conversation_id}/messages",
            json={"role": "user", "content": "standalone user message"},
            headers={"X-Contract-Version": "1"},
        )
        assert user_message.status_code == 201
        assert user_message.json()["message"]["role"] == "user"

        assistant_message = client.post(
            f"/api/chat/v1/conversations/{conversation_id}/messages",
            json={"role": "assistant", "content": "standalone assistant message", "task_id": 91},
            headers={"X-Contract-Version": "1"},
        )
        assert assistant_message.status_code == 201
        assert assistant_message.json()["message"]["task_id"] == 91

        transcript = client.get(
            f"/api/chat/v1/conversations/{conversation_id}/messages",
            headers={"X-Contract-Version": "1"},
        )
        assert [item["role"] for item in transcript.json()["messages"]] == ["user", "assistant"]

    assert (tmp_path / "chat.sqlite3").is_file()


def test_invalid_optional_learning_configuration_does_not_break_standalone_startup(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "invalid-learning.sqlite3"))
    monkeypatch.setenv("CHAT_LEARNING_API_ENABLED", "true")
    monkeypatch.setenv("CHAT_LEARNING_API_BASE_URL", "http://example.invalid")
    with TestClient(create_app()) as client:
        assert client.get("/healthz").status_code == 200

def test_remote_standalone_chat_binding_requires_opt_in_and_token(monkeypatch):
    monkeypatch.setenv("CHAT_BIND_HOST", "0.0.0.0")
    monkeypatch.setenv("CHAT_ALLOW_REMOTE_BIND", "1")
    monkeypatch.delenv("CHAT_API_TOKEN", raising=False)
    import pytest
    with pytest.raises(RuntimeError, match="CHAT_API_TOKEN"):
        create_app()


def test_remote_standalone_chat_api_requires_bearer_token(tmp_path, monkeypatch):
    monkeypatch.setenv("CHAT_MODULE_DB_PATH", str(tmp_path / "remote-chat.sqlite3"))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(tmp_path / "remote-audit.sqlite3"))
    monkeypatch.setenv("CHAT_BIND_HOST", "0.0.0.0")
    monkeypatch.setenv("CHAT_ALLOW_REMOTE_BIND", "1")
    monkeypatch.setenv("CHAT_API_TOKEN", "remote-chat-secret")
    with TestClient(create_app()) as client:
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/chat/v1/conversations").status_code == 401
        authorized = client.get(
            "/api/chat/v1/conversations",
            headers={"Authorization": "Bearer remote-chat-secret", "X-Contract-Version": "1"},
        )
        assert authorized.status_code == 200
