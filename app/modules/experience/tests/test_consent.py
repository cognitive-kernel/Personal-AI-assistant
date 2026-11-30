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
