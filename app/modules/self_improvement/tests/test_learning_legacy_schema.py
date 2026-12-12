from app.modules.self_improvement.api.learning_legacy_schema import LEGACY_MIGRATIONS


def test_self_improvement_owns_only_its_reviewed_legacy_migration_versions():
    assert [version for version, _name, _statements in LEGACY_MIGRATIONS] == [12, 13, 59]
    assert all(isinstance(name, str) and name for _version, name, _statements in LEGACY_MIGRATIONS)
    assert all(isinstance(statements, tuple) for _version, _name, statements in LEGACY_MIGRATIONS)
