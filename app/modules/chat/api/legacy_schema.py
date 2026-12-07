"""Chat-owned schema definitions for the shared legacy conversation database."""
LEGACY_MIGRATIONS = (
    (
        4,
        "persistent-chat-conversations",
        (
            """CREATE TABLE chat_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT 'گفتگوی جدید',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                task_id INTEGER UNIQUE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_chat_messages_conversation_id ON chat_messages(conversation_id, id)",
            "CREATE INDEX idx_chat_conversations_updated_at ON chat_conversations(updated_at DESC, id DESC)",
        ),
    ),
    (
        5,
        "chat-message-feedback",
        (
            """CREATE TABLE chat_message_feedback (
                message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
                rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
        ),
    ),
)
