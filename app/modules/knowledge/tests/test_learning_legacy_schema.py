from app.modules.knowledge.api.learning_legacy_schema import LEGACY_MIGRATIONS


def test_knowledge_owns_only_its_reviewed_legacy_migration_versions():
    assert [version for version, _name, _statements in LEGACY_MIGRATIONS] == [16,17,18,19,21,23,32,38,49,57]
    assert all(isinstance(name, str) and name for _version, name, _statements in LEGACY_MIGRATIONS)
    assert all(isinstance(statements, tuple) for _version, _name, statements in LEGACY_MIGRATIONS)
