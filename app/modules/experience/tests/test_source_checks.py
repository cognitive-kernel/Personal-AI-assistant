from types import SimpleNamespace

import pytest

from experience import source_checks


def _experience(urls=None):
    return {
        "id": 7, "version": 2,
        "source_evidence": [
            {"url": url, "claim": "Saved evidence"} for url in (
                urls or ["https://docs.example.org/guide"]
            )
        ],
    }


def _deps(item, fetch):
    return {
        "get_experience": lambda _id: item,
        "normalize_url": lambda url: url.split("#", 1)[0] if url.startswith("https://") else (_ for _ in ()).throw(ValueError("HTTPS required")),
        "validate_url": lambda _url: None,
        "fetch_document": fetch,
    }


def test_source_checks_persist_baseline_unchanged_and_changed(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = _experience()
    body = {"text": "A technical page body " * 8}
    deps = _deps(item, lambda url, hint, **kw: SimpleNamespace(title="Guide", text=body["text"]))
    first = source_checks.refresh_experience_sources(7, **deps)
    second = source_checks.refresh_experience_sources(7, **deps)
    body["text"] = "Changed technical page body " * 8
    third = source_checks.refresh_experience_sources(7, **deps)
    assert [first["checks"][0]["outcome"], second["checks"][0]["outcome"], third["checks"][0]["outcome"]] == ["baseline", "unchanged", "changed"]
    assert third["checks"][0]["previous_content_sha256"] == second["checks"][0]["content_sha256"]
    assert len(source_checks.list_source_checks(7)) == 3
    assert third["verified"] is False and third["experience_mutated"] is False
    from experience.database import connection
    with connection() as conn:
        tables = {row["name"] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
        assert "experience_source_checks" in tables
        assert "learning_experience_source_checks" not in tables
        assert conn.execute(
            "PRAGMA foreign_key_list(experience_source_checks)"
        ).fetchall() == []


def test_source_checks_block_rejected_urls_without_fetching(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = _experience(["http://internal.example/"])
    deps = _deps(item, lambda *args, **kwargs: pytest.fail("blocked URL must not be fetched"))
    result = source_checks.refresh_experience_sources(7, **deps)
    assert result["checks"][0]["outcome"] == "blocked"


def test_source_checks_are_bounded_to_three_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = _experience([f"https://docs.example.org/{i}" for i in range(5)])
    calls = []
    deps = _deps(item, lambda url, hint, **kw: (calls.append(url) or SimpleNamespace(title="Guide", text="x " * 20)))
    result = source_checks.refresh_experience_sources(7, **deps)
    assert len(calls) == 3
    assert len(result["checks"]) == 3


def test_source_checks_reject_invalid_identifiers(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    with pytest.raises(ValueError):
        source_checks.list_source_checks(True)


def test_source_check_storage_failure_is_not_misreported_as_fetch_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = _experience()
    deps = _deps(
        item,
        lambda url, hint, **kw: SimpleNamespace(title="Guide", text="Technical body " * 8),
    )

    def fail_record(**kwargs):
        raise RuntimeError("database write failed")

    monkeypatch.setattr(source_checks, "_record", fail_record)
    with pytest.raises(RuntimeError, match="database write failed"):
        source_checks.refresh_experience_sources(7, **deps)


def test_source_checks_reject_invalid_experience_version(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = _experience()
    item["version"] = True
    with pytest.raises(ValueError, match="version"):
        source_checks.refresh_experience_sources(
            7, **_deps(item, lambda *args, **kwargs: pytest.fail("must not fetch"))
        )


def test_source_checks_imports_versioned_external_export_idempotently(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    export_path = tmp_path / "source-check-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "experience-source-check-export",
        "version": 1,
        "records": [{
            "id": 13,
            "experience_id": 7,
            "experience_version": 2,
            "source_url": "https://docs.example.org/guide",
            "outcome": "unchanged",
            "content_sha256": "a" * 64,
            "previous_content_sha256": "a" * 64,
            "title": "Official guide",
            "error_kind": "",
            "checked_at": "2026-01-03T10:00:00Z",
            "created_at": "2026-01-03T10:00:00Z",
        }],
    }), encoding="utf-8")

    assert source_checks.import_source_checks_export(str(export_path)) == 1
    assert source_checks.import_source_checks_export(str(export_path)) == 1
    rows = source_checks.list_source_checks(7)
    assert rows[0]["id"] == 13
    assert rows[0]["outcome"] == "unchanged"
