"""Sandbox-owned schema definitions for the shared legacy settings database.

The Host applies these versioned statements during legacy database upgrades;
Sandbox owns the consent schema and its retirement from that legacy database.
"""
LEGACY_MIGRATIONS = (
    (
        2,
        "sandbox-execution-consent",
        (
            """CREATE TABLE sandbox_execution_consent (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0, 1)),
                policy_version TEXT NOT NULL DEFAULT 'sandbox-execution-v1',
                consented_at TEXT,
                revoked_at TEXT,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(enabled = 0 OR (consented_at IS NOT NULL AND revoked_at IS NULL))
            )""",
            """CREATE TABLE sandbox_execution_consent_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL
                    CHECK(event_type IN ('consent_granted', 'consent_revoked')),
                policy_version TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """INSERT INTO sandbox_execution_consent(
                   id, enabled, policy_version, updated_at
               ) VALUES (1, 0, 'sandbox-execution-v1', CURRENT_TIMESTAMP)""",
        ),
    ),
    (
        6,
        "move-sandbox-consent-to-sandbox-module",
        (
            "DROP TABLE sandbox_execution_consent_events",
            "DROP TABLE sandbox_execution_consent",
        ),
    ),
)
