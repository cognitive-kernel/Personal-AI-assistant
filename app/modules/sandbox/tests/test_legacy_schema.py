from app.modules.sandbox.api.legacy_schema import LEGACY_MIGRATIONS


def test_sandbox_owns_legacy_consent_schema_and_retirement():
    assert [version for version, _name, _sql in LEGACY_MIGRATIONS] == [2, 6]
    create_sql = "\n".join(LEGACY_MIGRATIONS[0][2])
    drop_sql = "\n".join(LEGACY_MIGRATIONS[1][2])
    assert "CREATE TABLE sandbox_execution_consent" in create_sql
    assert "sandbox_execution_consent_events" in create_sql
    assert "DROP TABLE sandbox_execution_consent" in drop_sql
