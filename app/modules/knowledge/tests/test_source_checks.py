from types import SimpleNamespace

import pytest

from knowledge import source_checks


def _claim(urls=None):
    return {
        "lifecycle_status": "active", "evidence_level": "L2_tested",
        "evidence": [
            {"source_type": "official_docs", "source_ref": url,
             "source_hash": "source-hash", "excerpt": "A verified excerpt from the official documentation."}
            for url in (urls or ["https://docs.example.org/guide"])
        ],
    }


def _ports(claim, body):
    return {
        "get_claim": lambda _id: claim,
        "mark_needs_review": lambda _id: None,
        "validate_url": lambda _url: None,
        "fetch_document": lambda url, _host, **kwargs: SimpleNamespace(title="Guide", text=body["text"]),
    }


def test_source_check_history_baseline_unchanged_changed(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    claim, body = _claim(), {"text": "A verified excerpt from the official documentation. " + "Technical content " * 40}
    ports = _ports(claim, body)
    first = source_checks.refresh_claim_sources(3, confirm=True, **ports)
    second = source_checks.refresh_claim_sources(3, confirm=True, **ports)
    body["text"] = "A verified excerpt from the official documentation. " + "Changed content " * 40
    third = source_checks.refresh_claim_sources(3, confirm=True, **ports)
    assert [first["checks"][0]["outcome"], second["checks"][0]["outcome"], third["checks"][0]["outcome"]] == ["baseline", "unchanged", "changed"]
    assert third["needs_review"] is True
    assert len(source_checks.list_source_checks(3)) == 3


def test_source_check_rejects_non_https_and_requires_confirmation(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    claim = _claim(["http://internal.example/"])
    calls = []
    ports = _ports(claim, {"text": ""})
    ports["fetch_document"] = lambda *a, **k: calls.append(a)
    with pytest.raises(ValueError, match="confirmation"):
        source_checks.refresh_claim_sources(3, confirm=False, **ports)
    result = source_checks.refresh_claim_sources(3, confirm=True, **ports)
    assert result["checks"][0]["outcome"] == "blocked"
    assert calls == []


def test_source_check_limits_to_three_sources(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    claim = _claim([f"https://docs.example.org/{i}" for i in range(5)])
    calls = []
    ports = _ports(claim, {"text": "A verified excerpt from the official documentation. " + "Technical " * 40})
    ports["fetch_document"] = lambda url, host, **kw: (calls.append(url) or SimpleNamespace(title="Guide", text="A verified excerpt from the official documentation. " + "Technical " * 40))
    result = source_checks.refresh_claim_sources(3, confirm=True, **ports)
    assert len(calls) == 3 and len(result["checks"]) == 3


def test_source_check_storage_errors_propagate(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    claim = _claim()
    ports = _ports(claim, {"text": "A verified excerpt from the official documentation. " + "Technical " * 40})
    monkeypatch.setattr(source_checks, "_record", lambda **kwargs: (_ for _ in ()).throw(RuntimeError("database write failed")))
    with pytest.raises(RuntimeError, match="database write failed"):
        source_checks.refresh_claim_sources(3, confirm=True, **ports)


def test_source_check_rejects_invalid_identifiers(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    with pytest.raises(ValueError):
        source_checks.list_source_checks(True)


def test_source_checks_imports_versioned_external_export_idempotently(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    export_path = tmp_path / "knowledge-source-check-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "knowledge-source-check-export",
        "version": 1,
        "records": [{
            "id": 11,
            "knowledge_id": 7,
            "source_ref": "https://docs.example.org/guide",
            "outcome": "unchanged",
            "previous_content_sha256": "a" * 64,
            "current_content_sha256": "a" * 64,
            "evidence_excerpt_sha256": "b" * 64,
            "error_kind": "",
            "checked_at": "2026-01-03T10:00:00Z",
        }],
    }), encoding="utf-8")

    assert source_checks.import_source_checks_export(str(export_path)) == 1
    assert source_checks.import_source_checks_export(str(export_path)) == 1
    rows = source_checks.list_source_checks(7)
    assert rows[0]["id"] == 11
    assert rows[0]["outcome"] == "unchanged"
