from pathlib import Path

from app import db, learning
from app.modules.learning.infrastructure import database as learning_database


def test_host_learning_module_store_is_separate_from_legacy_store(tmp_path, monkeypatch):
    legacy_path = tmp_path / "legacy-learning.db"
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(legacy_path))
    monkeypatch.setattr(db.defaults, "cloud_resources_db_path", str(tmp_path / "cloud-resources.db"))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.db"))
    monkeypatch.delenv("LEARNING_MODULE_DB_PATH", raising=False)

    db.init_databases()

    module_path = learning_database.database_path()
    assert module_path != Path(legacy_path).resolve()

    with learning.learning_connection() as module_connection:
        module_connection.execute(
            "CREATE TABLE IF NOT EXISTS module_owned_path_probe (id INTEGER PRIMARY KEY)"
        )
    with db.legacy_learning_connection() as legacy_connection:
        exists = legacy_connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='module_owned_path_probe'"
        ).fetchone()

    assert exists is None
