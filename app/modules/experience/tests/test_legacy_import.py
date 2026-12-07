import json
import sqlite3

from app.modules.experience.api import legacy_import


def test_experience_legacy_import_owns_record_export(tmp_path, monkeypatch):
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE learning_experiences (
            id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, problem TEXT,
            hypothesis TEXT, status TEXT, source_evidence_json TEXT,
            test_plan_json TEXT, test_results_json TEXT, takeaway TEXT,
            version INTEGER, created_at TEXT, updated_at TEXT
        );
        CREATE TABLE learning_experience_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, experience_id INTEGER,
            version INTEGER, topic TEXT, problem TEXT, hypothesis TEXT,
            status TEXT, source_evidence_json TEXT, test_plan_json TEXT,
            test_results_json TEXT, takeaway TEXT, created_at TEXT
        );
        INSERT INTO learning_experiences(topic,problem,hypothesis,status,source_evidence_json,
            test_plan_json,test_results_json,takeaway,version,created_at,updated_at)
        VALUES ('topic','problem','hypothesis','active','[]','[]','[]','',1,'now','now');
        INSERT INTO learning_experience_versions(experience_id,version,topic,problem,hypothesis,
            status,source_evidence_json,test_plan_json,test_results_json,takeaway,created_at)
        VALUES (1,1,'topic','problem','hypothesis','active','[]','[]','[]','', 'now');
    """)
    exports = {}
    def write_export(suffix, payload):
        path = tmp_path / suffix.lstrip(".")
        path.write_text(json.dumps(payload), encoding="utf-8")
        exports[suffix] = path
        return path
    monkeypatch.setattr(legacy_import.records, "import_records_export", lambda path: {"experiences": 1, "versions": 1})
    result = legacy_import.import_legacy_experience_records(
        connection, write_export=write_export,
        expected_counts={"experiences": 1, "versions": 1},
    )
    assert result == {"experiences": 1, "versions": 1}
    payload = json.loads(exports[".experience-records.json"].read_text(encoding="utf-8"))
    assert payload["version"] == 1
    assert payload["records"][0]["topic"] == "topic"
    assert payload["versions"][0]["experience_id"] == 1


def test_experience_legacy_embedding_import_enforces_empty_legacy_table(tmp_path, monkeypatch):
    connection = sqlite3.connect(":memory:")
    exports = {}
    def write_export(suffix, payload):
        path = tmp_path / suffix.lstrip(".")
        path.write_text(json.dumps(payload), encoding="utf-8")
        exports[suffix] = path
        return path
    monkeypatch.setattr(legacy_import.embedding_cache, "import_legacy_embedding_export", lambda path: 0)
    assert legacy_import.import_legacy_experience_embeddings(
        connection, write_export=write_export, expected_count=0
    ) == 0
    assert json.loads(exports[".experience-embeddings.json"].read_text(encoding="utf-8"))["records"] == []


def test_experience_legacy_table_ownership_is_limited_to_experience_records():
    assert legacy_import.LEGACY_DATA_TABLES == ("learning_experience_versions", "learning_experiences")
