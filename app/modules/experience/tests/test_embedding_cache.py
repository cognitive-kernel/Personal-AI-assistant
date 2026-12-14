import json
import sqlite3
from contextlib import closing

import pytest

from experience import embedding_cache


def test_embedding_cache_is_module_owned_versioned_and_has_no_cross_database_fk(tmp_path, monkeypatch):
    path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))
    items = [{"id": 11, "version": 3}, {"id": 12, "version": 1}]
    vectors = [[0.1, 0.2], [0.3, 0.4]]
    embedding_cache.save_embeddings(items, vectors, "test-model")

    cached = embedding_cache.get_cached_embeddings([(11, 3), (12, 1)], "test-model")
    assert cached == {(11, 3): [0.1, 0.2], (12, 1): [0.3, 0.4]}
    assert embedding_cache.cache_metrics()["rows"] == 2

    from experience.database import connection
    with connection() as conn:
        assert conn.execute("PRAGMA foreign_key_list(experience_embedding_cache)").fetchall() == []
        names = {
            row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert "experience_embedding_cache" in names
        assert "learning_experience_embeddings" not in names


def test_embedding_cache_replaces_old_versions_and_prunes_to_configured_bound(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    embedding_cache.save_embeddings(
        [{"id": 1, "version": 1}, {"id": 2, "version": 1}],
        [[1.0, 0.0], [0.0, 1.0]],
        "test-model",
        max_rows=2,
    )
    embedding_cache.save_embeddings(
        [{"id": 1, "version": 2}, {"id": 3, "version": 1}],
        [[0.5, 0.5], [0.2, 0.8]],
        "test-model",
        max_rows=2,
    )
    cached = embedding_cache.get_cached_embeddings(
        [(1, 1), (1, 2), (2, 1), (3, 1)], "test-model"
    )
    assert (1, 1) not in cached
    assert len(cached) <= 2
    assert embedding_cache.cache_metrics()["rows"] <= 2


def test_embedding_cache_imports_versioned_legacy_export_idempotently(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    legacy = tmp_path / "learning.sqlite3"
    with closing(sqlite3.connect(legacy)) as conn:
        conn.execute(
            """CREATE TABLE learning_experience_embeddings (
                experience_id INTEGER NOT NULL,
                experience_version INTEGER NOT NULL,
                model TEXT NOT NULL,
                dimensions INTEGER NOT NULL,
                embedding_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(experience_id, experience_version, model)
            )"""
        )
        conn.execute(
            """INSERT INTO learning_experience_embeddings(
                   experience_id,experience_version,model,dimensions,embedding_json
               ) VALUES (7,2,'legacy-model',2,'[1.0,0.0]')"""
        )
        conn.commit()
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT experience_id,experience_version,model,dimensions,embedding_json,created_at
               FROM learning_experience_embeddings ORDER BY experience_id,experience_version,model"""
        ).fetchall()

    export_path = tmp_path / "experience-embedding-export-v1.json"
    export_path.write_text(
        json.dumps({
            "format": "experience-embedding-export",
            "version": 1,
            "records": [dict(row) for row in rows],
        }),
        encoding="utf-8",
    )

    assert embedding_cache.import_legacy_embedding_export(str(export_path)) == 1
    assert embedding_cache.import_legacy_embedding_export(str(export_path)) == 1
    assert embedding_cache.get_cached_embeddings([(7, 2)], "legacy-model") == {
        (7, 2): [1.0, 0.0]
    }


def test_embedding_cache_rejects_unsupported_export_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    export_path = tmp_path / "unsupported.json"
    export_path.write_text(
        json.dumps({"format": "experience-embedding-export", "version": 99, "records": []}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unsupported or invalid"):
        embedding_cache.import_legacy_embedding_export(str(export_path))


@pytest.mark.parametrize(
    "items,vectors,model",
    [
        ([{"id": True, "version": 1}], [[1.0]], "model"),
        ([{"id": 1, "version": False}], [[1.0]], "model"),
        ([{"id": 1, "version": 1}], [[float("nan")]], "model"),
        ([{"id": 1, "version": 1}], [[1.0]], ""),
    ],
)
def test_embedding_cache_rejects_invalid_values(tmp_path, monkeypatch, items, vectors, model):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    with pytest.raises(ValueError):
        embedding_cache.save_embeddings(items, vectors, model)
