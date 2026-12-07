"""experience module-owned legacy schema migrations for the former shared Learning database.

The Host composes these versioned statements during backward-compatible legacy
database upgrades. Runtime module code uses its own private database and does
not import the shared legacy schema.
"""
LEGACY_MIGRATIONS = (
(
        5,
        "learning-experience-memory",
        (
            """CREATE TABLE IF NOT EXISTS learning_experiences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                problem TEXT NOT NULL,
                hypothesis TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'identified'
                    CHECK(status IN ('identified','researching','ready_to_test','testing',
                                     'verified','failed','needs_review')),
                source_evidence_json TEXT NOT NULL DEFAULT '[]',
                test_plan_json TEXT NOT NULL DEFAULT '[]',
                test_results_json TEXT NOT NULL DEFAULT '[]',
                takeaway TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX IF NOT EXISTS idx_learning_experiences_topic ON learning_experiences(topic, id DESC)",
            "CREATE INDEX IF NOT EXISTS idx_learning_experiences_status ON learning_experiences(status, id DESC)",
            """CREATE TABLE IF NOT EXISTS learning_experience_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experience_id INTEGER NOT NULL REFERENCES learning_experiences(id) ON DELETE CASCADE,
                version INTEGER NOT NULL CHECK(version >= 1),
                topic TEXT NOT NULL,
                problem TEXT NOT NULL,
                hypothesis TEXT NOT NULL,
                status TEXT NOT NULL,
                source_evidence_json TEXT NOT NULL,
                test_plan_json TEXT NOT NULL,
                test_results_json TEXT NOT NULL,
                takeaway TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(experience_id, version)
            )""",
            "CREATE INDEX IF NOT EXISTS idx_experience_versions_lookup ON learning_experience_versions(experience_id, version DESC)",
        ),
    ),
(
        6,
        "learning-experience-embedding-cache",
        (
            """CREATE TABLE IF NOT EXISTS learning_experience_embeddings (
                experience_id INTEGER NOT NULL REFERENCES learning_experiences(id) ON DELETE CASCADE,
                experience_version INTEGER NOT NULL CHECK(experience_version >= 1),
                model TEXT NOT NULL,
                dimensions INTEGER NOT NULL CHECK(dimensions > 0),
                embedding_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(experience_id, experience_version, model)
            )""",
            "CREATE INDEX IF NOT EXISTS idx_experience_embeddings_model ON learning_experience_embeddings(model, experience_version)",
        ),
    ),
(
        8,
        "experience-source-revalidation-history",
        (
            """CREATE TABLE learning_experience_source_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experience_id INTEGER NOT NULL REFERENCES learning_experiences(id) ON DELETE CASCADE,
                experience_version INTEGER NOT NULL CHECK(experience_version >= 1),
                source_url TEXT NOT NULL,
                outcome TEXT NOT NULL CHECK(outcome IN (
                    'baseline','unchanged','changed','unavailable','blocked'
                )),
                content_sha256 TEXT CHECK(content_sha256 IS NULL OR length(content_sha256) = 64),
                previous_content_sha256 TEXT CHECK(
                    previous_content_sha256 IS NULL OR length(previous_content_sha256) = 64
                ),
                title TEXT NOT NULL DEFAULT '',
                error_kind TEXT NOT NULL DEFAULT '',
                checked_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_experience_source_checks_latest ON learning_experience_source_checks(experience_id, source_url, checked_at DESC, id DESC)",
        ),
    ),
(
        9,
        "experience-explicit-retrieval-feedback",
        (
            """CREATE TABLE learning_experience_feedback (
                experience_id INTEGER PRIMARY KEY REFERENCES learning_experiences(id) ON DELETE CASCADE,
                rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
                updated_at TEXT NOT NULL
            )""",
            "CREATE INDEX idx_experience_feedback_rating ON learning_experience_feedback(rating, updated_at DESC)",
        ),
    ),
(
        30,
        "learning-experience-direct-relationships",
        (
            "ALTER TABLE learning_experiences ADD COLUMN related_knowledge_id INTEGER CHECK(related_knowledge_id IS NULL OR related_knowledge_id > 0)",
            "ALTER TABLE learning_experiences ADD COLUMN related_consensus_id INTEGER CHECK(related_consensus_id IS NULL OR related_consensus_id > 0)",
            "CREATE INDEX idx_learning_experiences_related_knowledge ON learning_experiences(related_knowledge_id, id DESC)",
            "CREATE INDEX idx_learning_experiences_related_consensus ON learning_experiences(related_consensus_id, id DESC)",
        ),
    ),
(
        52,
        "move-experience-source-check-history-to-experience-module",
        (
            "DROP TABLE learning_experience_source_checks",
        ),
    ),
(
        53,
        "move-experience-feedback-to-experience-module",
        (
            "DROP TABLE learning_experience_feedback",
        ),
    ),
(
        54,
        "move-experience-embedding-cache-to-experience-module",
        (
            "DROP TABLE learning_experience_embeddings",
        ),
    ),
(
        55,
        "move-experience-version-history-to-experience-module",
        (
            "DROP TABLE learning_experience_versions",
        ),
    ),
(
        56,
        "move-experience-records-to-experience-module",
        (
            "DROP TABLE learning_experiences",
        ),
    ),

    (
        34,
        "multi-evidence-temporary-knowledge-review",
        (
            "ALTER TABLE learning_experiences ADD COLUMN originating_knowledge_id INTEGER REFERENCES knowledge_items(id) ON DELETE SET NULL",
            "CREATE INDEX idx_experiences_originating_knowledge ON learning_experiences(originating_knowledge_id, id DESC)",
        ),
    ),

)
LEGACY_MIGRATIONS = tuple(sorted(LEGACY_MIGRATIONS, key=lambda item: item[0]))
