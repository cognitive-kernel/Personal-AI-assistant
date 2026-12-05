from sandbox_runner import consent


def test_consent_is_owned_by_sandbox_database_and_audited(tmp_path, monkeypatch):
    path = tmp_path / "sandbox.sqlite3"
    monkeypatch.setenv("SANDBOX_DB_PATH", str(path))

    initial = consent.get_consent()
    assert initial["enabled"] is False
    assert consent.is_enabled() is False

    granted = consent.grant_consent()
    assert granted["enabled"] is True
    assert consent.is_enabled() is True
    assert granted["events"][0]["event_type"] == "consent_granted"

    revoked = consent.revoke_consent()
    assert revoked["enabled"] is False
    assert consent.is_enabled() is False
    assert [event["event_type"] for event in revoked["events"][:2]] == [
        "consent_revoked", "consent_granted"
    ]
    assert path.is_file()


def test_consent_fails_closed_for_untracked_database(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("SANDBOX_DB_PATH", str(path))
    import sqlite3
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE foreign_table (id INTEGER)")
    connection.commit()
    connection.close()

    assert consent.is_enabled() is False
