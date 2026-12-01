import sqlite3
import pytest

from app.modules.self_improvement.database import ProposalStoreError, connection, initialize_store


def test_self_improvement_database_is_private_and_versioned(tmp_path, monkeypatch):
    path = tmp_path / "self-improvement.sqlite3"
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(path))
    initialize_store()
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM self_improvement_migrations").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM self_improvement_proposals").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM self_improvement_events").fetchone()[0] == 0
    assert path.is_file()


def test_self_improvement_database_fails_closed_on_unknown_schema(tmp_path, monkeypatch):
    path = tmp_path / "unknown.sqlite3"
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    with pytest.raises(ProposalStoreError, match="untracked schema"):
        initialize_store()
    conn = sqlite3.connect(path)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert tables == {"unrelated"}


def test_self_improvement_rejects_schema_drift_after_valid_migration(tmp_path, monkeypatch):
    path = tmp_path / "drifted.sqlite3"
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(path))
    initialize_store()
    conn = sqlite3.connect(path)
    conn.execute("ALTER TABLE self_improvement_proposals ADD COLUMN unreviewed TEXT")
    conn.commit()
    conn.close()

    with pytest.raises(ProposalStoreError, match="schema does not match"):
        initialize_store()


def test_self_improvement_rejects_future_migration_history(tmp_path, monkeypatch):
    path = tmp_path / "future.sqlite3"
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(path))
    initialize_store()
    conn = sqlite3.connect(path)
    conn.execute(
        "UPDATE self_improvement_migrations SET version=2 WHERE version=1"
    )
    conn.commit()
    conn.close()

    with pytest.raises(ProposalStoreError, match="history is incomplete or newer"):
        initialize_store()
