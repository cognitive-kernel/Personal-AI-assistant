"""Single migration stream for every table owned by the Experience package."""
from __future__ import annotations

from . import database
from .database import Migration

MIGRATIONS = (
    Migration(1, "experience-auto-capture-consent", (
        """CREATE TABLE IF NOT EXISTS experience_auto_capture_consent (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            policy_version TEXT NOT NULL DEFAULT 'experience-auto-capture-v1',
            consented_at TEXT,
            revoked_at TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(enabled = 0 OR (consented_at IS NOT NULL AND revoked_at IS NULL))
        )""",
        """CREATE TABLE IF NOT EXISTS experience_auto_capture_consent_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
            policy_version TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """INSERT OR IGNORE INTO experience_auto_capture_consent(
            id,enabled,policy_version,updated_at
        ) VALUES (1,0,'experience-auto-capture-v1',CURRENT_TIMESTAMP)""",
        "CREATE INDEX IF NOT EXISTS idx_experience_consent_events_created ON experience_auto_capture_consent_events(created_at DESC,id DESC)",
    )),
    Migration(2, "experience-explicit-feedback", (
        """CREATE TABLE IF NOT EXISTS experience_feedback (
            experience_id INTEGER PRIMARY KEY CHECK(experience_id > 0),
            rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
            updated_at TEXT NOT NULL
        )""",
        "CREATE INDEX IF NOT EXISTS experience_feedback_rating ON experience_feedback(rating, updated_at DESC)",
    )),
    Migration(3, "experience-source-check-history", (
        """CREATE TABLE IF NOT EXISTS experience_source_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experience_id INTEGER NOT NULL CHECK(experience_id > 0),
            experience_version INTEGER NOT NULL CHECK(experience_version >= 1),
            source_url TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK(outcome IN ('baseline','unchanged','changed','unavailable','blocked')),
            content_sha256 TEXT CHECK(content_sha256 IS NULL OR length(content_sha256) = 64),
            previous_content_sha256 TEXT CHECK(previous_content_sha256 IS NULL OR length(previous_content_sha256) = 64),
            title TEXT NOT NULL DEFAULT '',
            error_kind TEXT NOT NULL DEFAULT '',
            checked_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS experience_source_checks_latest ON experience_source_checks(experience_id, source_url, checked_at DESC, id DESC)",
    )),
    Migration(4, "experience-versioned-embedding-cache", (
        """CREATE TABLE IF NOT EXISTS experience_embedding_cache (
            experience_id INTEGER NOT NULL CHECK(experience_id > 0),
            experience_version INTEGER NOT NULL CHECK(experience_version >= 1),
            model TEXT NOT NULL CHECK(length(trim(model)) BETWEEN 1 AND 200),
            dimensions INTEGER NOT NULL CHECK(dimensions BETWEEN 1 AND 8192),
            embedding_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(experience_id, experience_version, model)
        )""",
        "CREATE INDEX IF NOT EXISTS experience_embedding_cache_model ON experience_embedding_cache(model, experience_version)",
    )),

    Migration(5, "experience-records-and-version-history", (
        """CREATE TABLE IF NOT EXISTS experience_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            problem TEXT NOT NULL,
            hypothesis TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'identified'
                CHECK(status IN ('identified','researching','ready_to_test','testing','verified','failed','needs_review')),
            source_evidence_json TEXT NOT NULL DEFAULT '[]',
            test_plan_json TEXT NOT NULL DEFAULT '[]',
            test_results_json TEXT NOT NULL DEFAULT '[]',
            takeaway TEXT NOT NULL DEFAULT '',
            version INTEGER NOT NULL DEFAULT 1 CHECK(version >= 1),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS experience_records_topic ON experience_records(topic, id DESC)",
        "CREATE INDEX IF NOT EXISTS experience_records_status ON experience_records(status, id DESC)",
        """CREATE TABLE IF NOT EXISTS experience_versions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            experience_id INTEGER NOT NULL REFERENCES experience_records(id) ON DELETE CASCADE,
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
        "CREATE INDEX IF NOT EXISTS experience_versions_lookup ON experience_versions(experience_id, version DESC)",
    )),
    Migration(6, "experience-external-domain-relationships", (
        "ALTER TABLE experience_records ADD COLUMN related_knowledge_id INTEGER CHECK(related_knowledge_id IS NULL OR related_knowledge_id > 0)",
        "ALTER TABLE experience_records ADD COLUMN related_consensus_id INTEGER CHECK(related_consensus_id IS NULL OR related_consensus_id > 0)",
        "CREATE INDEX IF NOT EXISTS experience_records_related_knowledge ON experience_records(related_knowledge_id, id DESC)",
        "CREATE INDEX IF NOT EXISTS experience_records_related_consensus ON experience_records(related_consensus_id, id DESC)",
    )),
    Migration(7, "experience-originating-knowledge-reference", (
        "ALTER TABLE experience_records ADD COLUMN originating_knowledge_id INTEGER CHECK(originating_knowledge_id IS NULL OR originating_knowledge_id > 0)",
        "CREATE INDEX IF NOT EXISTS experience_records_originating_knowledge ON experience_records(originating_knowledge_id, id DESC)",
    )),
)


def initialize_store() -> None:
    """Initialize all Experience-owned tables through one monotonic migration history."""
    database.initialize_store(MIGRATIONS, migration_table="experience_schema_migrations")
