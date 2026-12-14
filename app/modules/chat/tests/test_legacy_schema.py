from app.modules.chat.api.legacy_schema import LEGACY_MIGRATIONS


def test_chat_owns_legacy_conversation_and_feedback_schema():
    assert [version for version, _name, _sql in LEGACY_MIGRATIONS] == [4, 5]
    create_sql = "\n".join(statement for _version, _name, statements in LEGACY_MIGRATIONS for statement in statements)
    assert "CREATE TABLE chat_conversations" in create_sql
    assert "CREATE TABLE chat_messages" in create_sql
    assert "CREATE TABLE chat_message_feedback" in create_sql
