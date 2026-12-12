import sqlite3

from app import cloud_resources, db, main, storage_health, task_manager


def _configure(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning-legacy.db"))
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.db"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task_runtime.db"))
    monkeypatch.setattr(
        db.defaults, "cloud_resources_db_path", str(tmp_path / "cloud_resources.db")
    )
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "cloud_resources.db"))


def test_storage_health_reports_all_versioned_stores_healthy_without_paths(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)
    db.init_databases()
    cloud_resources.initialize_store()
    task_manager.initialize_task_store()

    result = storage_health.check_storage_health()

    assert result["status"] == "ok"
    assert result["read_only"] is True
    assert result["repair_performed"] is False
    assert {item["name"] for item in result["databases"]} == {
        "settings", "learning", "cloud_resources", "task_runtime"
    }
    assert all(item["status"] == "ok" for item in result["databases"])
    assert all(item["integrity"] == "ok" for item in result["databases"])
    assert all(item["migration_history_valid"] for item in result["databases"])
    assert all(item["schema_fingerprint_matches"] for item in result["databases"])
    assert str(tmp_path) not in str(result)


def test_storage_health_is_read_only_and_does_not_create_missing_files(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)

    result = storage_health.check_storage_health()

    assert result["status"] == "degraded"
    assert all(item["status"] == "missing" for item in result["databases"])
    assert not (tmp_path / "settings.db").exists()
    assert not (tmp_path / "learning.db").exists()
    assert not (tmp_path / "cloud_resources.db").exists()
    assert not (tmp_path / "task_runtime.db").exists()


def test_storage_health_detects_schema_drift_without_repairing_it(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)
    db.init_databases()
    cloud_resources.initialize_store()
    task_manager.initialize_task_store()
    with sqlite3.connect(tmp_path / "learning.db") as connection:
        connection.execute("CREATE TABLE untracked_health_drift (id INTEGER PRIMARY KEY)")

    result = storage_health.check_storage_health()
    learning = next(item for item in result["databases"] if item["name"] == "learning")

    assert result["status"] == "degraded"
    assert learning["status"] == "schema_drift"
    assert learning["integrity"] == "ok"
    with sqlite3.connect(tmp_path / "learning.db") as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='untracked_health_drift'"
        ).fetchone() is not None



def test_general_health_does_not_disclose_database_filesystem_paths(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)
    db.init_databases()
    monkeypatch.setattr(main, "detect_hardware", lambda: {"cpu_count": 2})
    monkeypatch.setattr(main, "runtime_limits", lambda settings, hardware: {"workers": 1})
    monkeypatch.setattr(main.ollama, "health", lambda: {"status": "ok"})

    result = main.api_health()

    assert result["storage"]["separate"] is True
    assert str(tmp_path) not in str(result)
    assert db.defaults.settings_db_path not in str(result)
    assert db.defaults.learning_db_path not in str(result)



def test_local_dashboard_exposes_read_only_storage_health_panel():
    from pathlib import Path

    page = (Path(__file__).parents[1] / "app" / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'id="storage-health-section"' in page
    assert 'id="refresh-storage-health"' in page
    assert 'id="storage-health-output"' in page
    assert 'api("/api/health/storage")' in page
    assert "فقط‌خواندنی است" in page


def test_storage_health_validates_cloud_module_owned_migration_history(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)
    db.init_databases()
    cloud_resources.initialize_store()
    task_manager.initialize_task_store()

    result = storage_health.check_storage_health()
    cloud = next(item for item in result["databases"] if item["name"] == "cloud_resources")
    assert cloud["status"] == "ok"
    assert cloud["schema_version"] == 10
    assert cloud["expected_schema_version"] == 10
    assert cloud["migration_history_valid"] is True
    assert cloud["schema_fingerprint_matches"] is True


def test_storage_health_detects_cloud_module_schema_drift_without_repairing(tmp_path, monkeypatch):
    _configure(tmp_path, monkeypatch)
    db.init_databases()
    cloud_resources.initialize_store()
    task_manager.initialize_task_store()
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute("CREATE TABLE unexpected_cloud_table (id INTEGER PRIMARY KEY)")

    result = storage_health.check_storage_health()
    cloud = next(item for item in result["databases"] if item["name"] == "cloud_resources")
    assert cloud["status"] == "schema_drift"
    assert cloud["migration_history_valid"] is True
    assert cloud["schema_fingerprint_matches"] is False
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='unexpected_cloud_table'"
        ).fetchone() is not None
