# Task Runtime contracts

Standalone standard-library-only contracts and serialization primitives for durable task processing.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `task_runtime`.

## Scope

This initial portable slice contains task status/retry constants, public error types, timezone-safe timestamp serialization, bounded JSON serialization, task-row deserialization, and a versioned keyset-pagination cursor codec. It does **not** yet contain the queue repository, SQLite persistence, lease/fencing state machine, worker, scheduler, task handlers, API routes or UI. Those components must be migrated with independent storage adapters and no imports from Host or other modules.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
