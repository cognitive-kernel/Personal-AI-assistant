import pytest

from experience import feedback


def test_feedback_is_stored_in_experience_database_and_requires_verified_parent(tmp_path, monkeypatch):
    path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))
    status = {"value": "identified"}
    get_status = lambda _id: status["value"]
    with pytest.raises(ValueError, match="verified"):
        feedback.set_feedback(7, 1, get_experience_status=get_status)
    status["value"] = "verified"
    saved = feedback.set_feedback(7, -1, get_experience_status=get_status)
    assert saved["experience_id"] == 7 and saved["rating"] == -1
    assert feedback.get_feedback_map([7])[7]["rating"] == -1
    assert feedback.delete_feedback(7, get_experience_status=get_status) is True
    assert feedback.get_feedback_map([7]) == {}
    assert path.is_file()


def test_feedback_schema_has_no_cross_module_foreign_key(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    feedback.get_feedback_map()
    from experience.database import connection
    with connection() as conn:
        assert conn.execute("PRAGMA foreign_key_list(experience_feedback)").fetchall() == []
        names = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "experience_feedback" in names
        assert "learning_experience_feedback" not in names


def test_feedback_rejects_invalid_ids_and_ratings(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    with pytest.raises(ValueError):
        feedback.get_feedback_map([True])
    with pytest.raises(ValueError):
        feedback.set_feedback(7, True, get_experience_status=lambda _id: "verified")


def test_feedback_imports_versioned_external_export_idempotently(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    export_path = tmp_path / "feedback-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "experience-feedback-export",
        "version": 1,
        "records": [
            {"experience_id": 41, "rating": 1, "updated_at": "2026-01-02T10:00:00Z"},
            {"experience_id": 42, "rating": -1, "updated_at": "2026-01-02T11:00:00Z"},
        ],
    }), encoding="utf-8")

    assert feedback.import_feedback_export(str(export_path)) == 2
    assert feedback.import_feedback_export(str(export_path)) == 2
    saved = feedback.get_feedback_map([41, 42])
    assert saved[41]["rating"] == 1
    assert saved[42]["rating"] == -1
