# Task Runtime

Standard-library-only task contracts, serialization primitives, and a worker-thread scheduler with an injected worker factory.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `task_runtime`.

## Scope

This portable slice contains task status/retry constants, public error types, timezone-safe timestamp serialization, bounded JSON serialization, task-row deserialization, a versioned keyset-pagination cursor codec, and a scheduler that manages worker-thread lifecycle through an injected worker factory. The Host adapter supplies its durable TaskWorker implementation. The queue repository, task tables, lease/fencing state machine, worker implementation, task handlers, API routes and UI remain Host-owned and must be migrated before this package can be marked standalone.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The database foundation is in place; task queue tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
