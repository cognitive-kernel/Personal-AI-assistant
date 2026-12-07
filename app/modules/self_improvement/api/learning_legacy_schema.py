"""self improvement module-owned legacy schema migrations for the former shared Learning database.

The Host composes these versioned statements during backward-compatible legacy
database upgrades. Runtime module code uses its own private database and does
not import the shared legacy schema.
"""
LEGACY_MIGRATIONS = (
(
        12,
        "self-improvement-schema-owned-by-module",
        (),
    ),
(
        13,
        "self-improvement-isolated-syntax-check-owned-by-module",
        (),
    ),
)
