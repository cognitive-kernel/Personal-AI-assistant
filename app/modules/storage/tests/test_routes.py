import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from storage.api.routes import create_storage_router


def test_storage_backup_api_uses_injected_ports_and_never_exposes_paths(tmp_path):
    root = tmp_path / "backups"

    def backup(destination):
        destination.mkdir(parents=True)
        manifest = {
            "format_version": 3,
            "created_at": "2026-12-01T10:00:00Z",
            "databases": {
                "settings": {}, "learning": {}, "cloud_resources": {}, "task_runtime": {},
            },
        }
        (destination / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def restore(source, destination):
        destination.mkdir(parents=True)
        return {"settings": {}, "learning": {}, "cloud_resources": {}, "task_runtime": {}}

    app = FastAPI()
    app.include_router(create_storage_router(
        backup_root=lambda: root,
        backup_configured_databases=backup,
        restore_databases=restore,
        backup_restore_error=RuntimeError,
        require_client=lambda: None,
    ))
    client = TestClient(app)

    created = client.post("/api/storage/backups", json={"confirm": True})
    assert created.status_code == 201
    assert created.json()["verified"] is True
    assert str(tmp_path) not in created.text

    listed = client.get("/api/storage/backups")
    assert listed.status_code == 200
    assert listed.json()["count"] == 1

    backup_id = created.json()["id"]
    staged = client.post(
        f"/api/storage/backups/{backup_id}/restore", json={"confirm": True}
    )
    assert staged.status_code == 201
    assert staged.json()["live_databases_changed"] is False
    assert str(tmp_path) not in staged.text


def test_storage_backup_api_requires_confirmation_and_auth_port():
    app = FastAPI()
    app.include_router(create_storage_router(
        backup_root=lambda: "/tmp/storage-test",
        backup_configured_databases=lambda _path: {},
        restore_databases=lambda _source, _destination: {},
        backup_restore_error=RuntimeError,
        require_client=lambda: None,
    ))
    response = TestClient(app).post("/api/storage/backups", json={"confirm": False})
    assert response.status_code == 422
