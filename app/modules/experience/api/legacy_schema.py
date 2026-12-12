"""Experience-owned schema definitions for the shared legacy settings database."""
LEGACY_MIGRATIONS = (
    (
        3,
        "opt-in-experience-auto-capture-consent",
        (
            """CREATE TABLE experience_auto_capture_consent (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0, 1)),
                policy_version TEXT NOT NULL DEFAULT 'experience-auto-capture-v1',
                consented_at TEXT,
                revoked_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(enabled = 0 OR (consented_at IS NOT NULL AND revoked_at IS NULL))
            )""",
            """CREATE TABLE experience_auto_capture_consent_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL
                    CHECK(event_type IN ('consent_granted', 'consent_revoked')),
                policy_version TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """INSERT INTO experience_auto_capture_consent(
                   id, enabled, policy_version, updated_at
               ) VALUES (1, 0, 'experience-auto-capture-v1', CURRENT_TIMESTAMP)""",
        ),
    ),
    (
        7,
        "move-experience-consent-to-experience-module",
        (
            "DROP TABLE experience_auto_capture_consent_events",
            "DROP TABLE experience_auto_capture_consent",
        ),
    ),
)
