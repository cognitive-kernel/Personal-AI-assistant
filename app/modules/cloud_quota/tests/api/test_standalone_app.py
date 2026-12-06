from __future__ import annotations

from fastapi.testclient import TestClient

from cloud_quota.api.app import create_app
from cloud_quota.api.security import require_loopback_client


def test_standalone_cloud_quota_app_owns_api_and_database(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(tmp_path / "cloud-quota.sqlite3"))
    app = create_app()
    app.dependency_overrides[require_loopback_client] = lambda: None

    with TestClient(app) as client:
        health = client.get("/healthz")
        assert health.status_code == 200
        assert health.json() == {
            "module": "cloud_quota",
            "status": "ok",
            "contract_version": 1,
        }

        kaggle = client.get("/api/cloud-resources/kaggle-quota")
        assert kaggle.status_code == 200
        assert kaggle.json()["consent"]["enabled"] is False
        assert kaggle.json()["snapshots"] == []

        oci = client.get("/api/cloud-resources/oci-limits")
        assert oci.status_code == 200
        assert oci.json()["execution_authorized"] is False

    assert (tmp_path / "cloud-quota.sqlite3").is_file()
