from __future__ import annotations

import sqlite3

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient

from storage.api.app import create_app
from storage.api.security import require_loopback_client


def _database(path, table):
    with sqlite3.connect(path) as connection:
        connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute(f"INSERT INTO {table}(value) VALUES ('preserved')")


def test_standalone_storage_app_owns_backup_configuration_and_restore(tmp_path, monkeypatch):
    databases = {
        "settings": tmp_path / "settings.sqlite3",
        "learning": tmp_path / "learning.sqlite3",
        "cloud_resources": tmp_path / "cloud-resources.sqlite3",
        "task_runtime": tmp_path / "task-runtime.sqlite3",
    }
    for role, path in databases.items():
        _database(path, role)
    monkeypatch.setenv("STORAGE_BACKUP_ROOT", str(tmp_path / "backups"))
    monkeypatch.setenv("STORAGE_SETTINGS_DB_PATH", str(databases["settings"]))
    monkeypatch.setenv("STORAGE_LEARNING_DB_PATH", str(databases["learning"]))
    monkeypatch.setenv("STORAGE_CLOUD_RESOURCES_DB_PATH", str(databases["cloud_resources"]))
    monkeypatch.setenv("STORAGE_TASK_RUNTIME_DB_PATH", str(databases["task_runtime"]))

    app = create_app()
    app.dependency_overrides[require_loopback_client] = lambda: None
    with TestClient(app) as client:
        assert client.get("/healthz").json()["module"] == "storage"
        created = client.post("/api/storage/backups", json={"confirm": True})
        assert created.status_code == 201
        assert created.json()["complete"] is True
        assert set(created.json()["database_roles"]) == set(databases)

        backup_id = created.json()["id"]
        staged = client.post(
            f"/api/storage/backups/{backup_id}/restore",
            json={"confirm": True},
        )
        assert staged.status_code == 201
        assert staged.json()["live_databases_changed"] is False
        assert set(staged.json()["database_roles"]) == set(databases)

    assert all(path.is_file() for path in databases.values())


def test_standalone_database_file_contract_is_versioned():
    from pathlib import Path
    manifest = (Path(__file__).resolve().parents[1] / "module.toml").read_text(encoding="utf-8")
    assert "[optional_dependencies.application_databases]" in manifest
    assert "contract_version = 3" in manifest
    assert "STORAGE_TASK_RUNTIME_DB_PATH" in manifest
    assert "without_mutating_source_or_destination" in manifest


def test_storage_manifest_declares_standalone_after_all_acceptance_gates_pass():
    from pathlib import Path
    manifest = (Path(__file__).resolve().parents[1] / "module.toml").read_text(encoding="utf-8")
    assert "standalone = true" in manifest
    assert "standalone = false" not in manifest
    assert 'entrypoint = "storage.api.app:create_app"' in manifest
    assert 'authentication = "module_owned_loopback_peer_check"' in manifest
    assert "[optional_dependencies.application_databases]" in manifest
    assert "contract_version = 3" in manifest



def _request_with_client(host):
    return Request({
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/healthz",
        "raw_path": b"/healthz",
        "query_string": b"",
        "headers": [],
        "client": (host, 54321) if host is not None else None,
        "server": ("127.0.0.1", 8013),
    })


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "::1"])
def test_storage_loopback_auth_accepts_ipv4_and_ipv6_loopback(host):
    from storage.api.security import require_loopback_client

    assert require_loopback_client(_request_with_client(host)) is None


@pytest.mark.parametrize("host", ["192.168.1.10", "2001:db8::1", "localhost", ""])
def test_storage_loopback_auth_rejects_non_ip_and_non_loopback_clients(host):
    from storage.api.security import require_loopback_client

    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request_with_client(host))
    assert error.value.status_code == 403


def test_storage_loopback_auth_rejects_missing_client():
    from storage.api.security import require_loopback_client

    with pytest.raises(HTTPException) as error:
        require_loopback_client(_request_with_client(None))
    assert error.value.status_code == 403
