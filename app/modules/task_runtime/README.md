# Task Runtime

Standard-library-only durable task queue, event history, lease/fencing, checkpoint, task controls, serialization contracts, and worker-thread scheduler.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `task_runtime`.

## Scope

This package owns the durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. Its public API is exposed through `task_runtime` and does not import Host, Platform, Storage, Learning, or another application module.

The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. The event triggers and all queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

The package exposes `mutation_guard(...)` for domain writers. It holds the same OS-level cross-process lock used by queue mutations, verifies task owner, expiry, epoch, type and exact payload, and yields a final `assert_current()` check that must run inside the domain transaction immediately before commit. POSIX uses `flock`; Windows uses a byte-range lock. Lock symlinks/reparse points are rejected. All Python/PowerShell/C#/POSIX external writers still need to adopt this protocol before the queue can replace the legacy Learning DB.

The portable allow-listed worker and worker-thread scheduler are included. The Host still owns the application-specific handler registry and may inject its usage-metrics context through `usage_capture`; no handler or metrics implementation is imported by this package. The package is intentionally marked `standalone = false` until Host wiring and every Python/PowerShell/C#/POSIX writer and reader use this API, the legacy importer has been executed and reconciled, and CI plus crash/restart acceptance tests pass.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `task_runtime.api.routes.create_task_router`. The router receives queue operations, feature-managed task types, optional linked-learning cancellation, error types and authentication as explicit ports. It does not import Host or feature modules. The Host adapter supplies the feature policy and loopback authentication.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed handling of untracked schema objects, exact schema-drift checks, and integrity/foreign-key validation. Existing databases are backed up and verified before a pending schema upgrade. It does not import the Storage module or Host database code.

The private queue schema and repositories are now module-owned. The remaining cutover work is to migrate every Host and external writer/reader to this API, run the legacy importer under a controlled quiescence window, verify counts and hashes, and only then retire the legacy Learning tables.
