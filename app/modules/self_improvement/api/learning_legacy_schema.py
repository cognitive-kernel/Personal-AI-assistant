"""self improvement module-owned legacy schema migrations for the former shared Learning database.

The Host composes these versioned statements during backward-compatible legacy
database upgrades. Runtime module code uses its own private database and does
not import the shared legacy schema.
"""
LEGACY_MIGRATIONS = (
(
        12,
        "governed-self-improvement-proposals",
        (
            """CREATE TABLE self_improvement_proposals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 160),
                rationale TEXT NOT NULL CHECK(length(trim(rationale)) BETWEEN 1 AND 4000),
                patch_text TEXT NOT NULL,
                patch_sha256 TEXT NOT NULL CHECK(length(patch_sha256) = 64),
                status TEXT NOT NULL DEFAULT 'proposed'
                    CHECK(status IN ('proposed','validated','approved_for_pr','rejected')),
                base_commit_sha TEXT NOT NULL CHECK(length(base_commit_sha) BETWEEN 40 AND 64),
                validation_report_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                validated_at TEXT,
                approved_at TEXT,
                rejected_at TEXT
            )""",
            "CREATE INDEX idx_self_improvement_proposals_status ON self_improvement_proposals(status, updated_at DESC)",
            """CREATE TABLE self_improvement_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proposal_id INTEGER NOT NULL REFERENCES self_improvement_proposals(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL CHECK(event_type IN ('proposed','validated','approved_for_pr','rejected')),
                actor TEXT NOT NULL CHECK(actor = 'local_user'),
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
            "CREATE INDEX idx_self_improvement_events_proposal ON self_improvement_events(proposal_id, id)",
        ),
    ),
(
        13,
        "self-improvement-isolated-syntax-check",
        (
            "ALTER TABLE self_improvement_proposals ADD COLUMN static_check_json TEXT",
            "ALTER TABLE self_improvement_proposals ADD COLUMN static_checked_at TEXT",
            "ALTER TABLE self_improvement_events RENAME TO self_improvement_events_v12",
            "DROP INDEX idx_self_improvement_events_proposal",
            """CREATE TABLE self_improvement_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                proposal_id INTEGER NOT NULL REFERENCES self_improvement_proposals(id) ON DELETE CASCADE,
                event_type TEXT NOT NULL CHECK(event_type IN ('proposed','validated','static_checked','approved_for_pr','rejected')),
                actor TEXT NOT NULL CHECK(actor = 'local_user'),
                details_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
            """INSERT INTO self_improvement_events(id, proposal_id, event_type, actor, details_json, created_at)
               SELECT id, proposal_id, event_type, actor, details_json, created_at
               FROM self_improvement_events_v12 ORDER BY id""",
            "DROP TABLE self_improvement_events_v12",
            "CREATE INDEX idx_self_improvement_events_proposal ON self_improvement_events(proposal_id, id)",
        ),
    ),
    (
        59,
        "retire-legacy-self-improvement-ledger",
        (
            "DROP TABLE IF EXISTS self_improvement_events",
            "DROP TABLE IF EXISTS self_improvement_proposals",
        ),
    ),

)
