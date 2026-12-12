from app.modules.experience.api.learning_legacy_schema import LEGACY_MIGRATIONS


def test_experience_owns_only_its_reviewed_legacy_migration_versions():
    assert [version for version, _name, _statements in LEGACY_MIGRATIONS] == [5,6,8,9,30,52,53,54,55,56]
    assert all(isinstance(name, str) and name for _version, name, _statements in LEGACY_MIGRATIONS)
    assert all(isinstance(statements, tuple) for _version, _name, statements in LEGACY_MIGRATIONS)
