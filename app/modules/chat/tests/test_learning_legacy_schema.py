from chat import migrate_legacy_learning_audit
from chat.api.learning_legacy_schema import (
    CHAT_AUDIT_RETIREMENT_VERSION,
    LEGACY_MIGRATIONS,
)


def test_chat_owns_only_its_reviewed_legacy_migration_versions():
    assert [version for version, _name, _statements in LEGACY_MIGRATIONS] == [7, 51]
    assert CHAT_AUDIT_RETIREMENT_VERSION == 51
    assert all(isinstance(name, str) and name for _version, name, _statements in LEGACY_MIGRATIONS)
    assert all(isinstance(statements, tuple) for _version, _name, statements in LEGACY_MIGRATIONS)
    assert callable(migrate_legacy_learning_audit)
