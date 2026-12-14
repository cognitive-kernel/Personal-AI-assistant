from app.modules.learning.api.learning_legacy_schema import LEGACY_MIGRATIONS


def test_learning_owns_only_its_reviewed_legacy_migration_versions():
    assert [version for version, _name, _statements in LEGACY_MIGRATIONS] == [2,4,10,11,20,22,24,25,26,27,28,29,31,35,36,37,39,40,41,42,43,44,45,46,47,58]
    assert all(isinstance(name, str) and name for _version, name, _statements in LEGACY_MIGRATIONS)
    assert all(isinstance(statements, tuple) for _version, _name, statements in LEGACY_MIGRATIONS)
