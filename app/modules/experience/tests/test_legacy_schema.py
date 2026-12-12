from app.modules.experience.api.legacy_schema import LEGACY_MIGRATIONS


def test_experience_owns_legacy_auto_capture_consent_schema_and_retirement():
    assert [version for version, _name, _sql in LEGACY_MIGRATIONS] == [3, 7]
    create_sql = "\n".join(LEGACY_MIGRATIONS[0][2])
    drop_sql = "\n".join(LEGACY_MIGRATIONS[1][2])
    assert "CREATE TABLE experience_auto_capture_consent" in create_sql
    assert "experience_auto_capture_consent_events" in create_sql
    assert "DROP TABLE experience_auto_capture_consent" in drop_sql
