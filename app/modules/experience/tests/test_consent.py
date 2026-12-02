from experience import consent


def test_auto_capture_consent_is_owned_by_experience_database(tmp_path, monkeypatch):
    path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))

    initial = consent.get_consent()
    assert initial["enabled"] is False
    assert initial["events"] == []
    granted = consent.grant_consent()
    assert granted["enabled"] is True
    assert consent.is_enabled() is True
    revoked = consent.revoke_consent()
    assert revoked["enabled"] is False
    assert consent.is_enabled() is False
    assert [event["event_type"] for event in revoked["events"][:2]] == [
        "consent_revoked", "consent_granted"
    ]
    assert path.is_file()


def test_auto_capture_consent_fails_closed_for_untracked_database(tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE foreign_table (id INTEGER)")
    connection.commit()
    connection.close()

    assert consent.is_enabled() is False


def test_consent_imports_versioned_external_export_idempotently(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    export_path = tmp_path / "consent-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "experience-consent-export",
        "version": 1,
        "state": {
            "enabled": 1,
            "policy_version": "experience-auto-capture-v1",
            "consented_at": "2026-01-01T10:00:00Z",
            "revoked_at": None,
            "updated_at": "2026-01-01T10:00:00Z",
        },
        "events": [{
            "id": 8,
            "event_type": "consent_granted",
            "policy_version": "experience-auto-capture-v1",
            "created_at": "2026-01-01T10:00:00Z",
        }],
    }), encoding="utf-8")

    assert consent.import_consent_export(str(export_path)) == {"events": 1, "state": 1}
    assert consent.import_consent_export(str(export_path)) == {"events": 1, "state": 1}
    saved = consent.get_consent()
    assert saved["enabled"] is True
    assert saved["events"][0]["id"] == 8
