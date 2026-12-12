import json
import sqlite3

from app.modules.knowledge.api import legacy_import


def test_knowledge_legacy_import_owns_source_index_export(tmp_path, monkeypatch):
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript("""
        CREATE TABLE knowledge_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT,
            content_hash TEXT, license_note TEXT, status TEXT, fetched_at TEXT,
            created_at TEXT
        );
        CREATE TABLE knowledge_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, source_id INTEGER,
            chunk_index INTEGER, content TEXT, embedding_json TEXT, embedding_model TEXT
        );
        INSERT INTO knowledge_sources(url,title,content_hash,license_note,status,fetched_at,created_at)
        VALUES ('https://example.test','Example','hash','license','ready','now','now');
        INSERT INTO knowledge_chunks(source_id,chunk_index,content,embedding_json,embedding_model)
        VALUES (1,0,'text','[]','model');
    """)
    exports = {}
    def write_export(suffix, payload):
        path = tmp_path / suffix.lstrip(".")
        path.write_text(json.dumps(payload), encoding="utf-8")
        exports[suffix] = path
        return path
    monkeypatch.setattr(legacy_import.source_index, "import_source_index_export", lambda path: {"sources": 1, "chunks": 1})
    result = legacy_import.import_legacy_source_index(
        connection, write_export=write_export, expected_counts={"sources": 1, "chunks": 1}
    )
    assert result == {"sources": 1, "chunks": 1}
    payload = json.loads(exports[".knowledge-source-index.json"].read_text(encoding="utf-8"))
    assert payload["version"] == 1
    assert payload["sources"][0]["url"] == "https://example.test"
    assert payload["chunks"][0]["content"] == "text"


def test_knowledge_legacy_table_ownership_is_limited_to_source_index():
    assert legacy_import.LEGACY_DATA_TABLES == ("knowledge_chunks", "knowledge_sources")
