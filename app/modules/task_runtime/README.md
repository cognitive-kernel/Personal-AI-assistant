# Task Runtime

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Standard-library-only durable task queue, event history, lease/fencing, checkpoint, task controls, serialization contracts, and worker-thread scheduler.

## Package layout

- `domain/`: task contracts, status constants, serialization rules, and lease ownership semantics.
- `application/`: task controls, manager facade, runtime scheduler, mutation guard, and worker orchestration.
- `infrastructure/`: private SQLite database, migrations, repositories, OS locking, and legacy import.
- `api/`: standalone versioned HTTP application factory with module-owned queue operations, task-type policy, loopback authentication, and optional bearer-token validation.
- `scripts/`: module-owned diagnostic and maintenance commands.
- `tests/`: tests owned exclusively by this module.

The former root imports remain compatibility aliases. Implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the package as `task_runtime`. To install the optional HTTP server, run `python -m pip install '.[http]'`.

## Database ownership

The module owns its durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. Event triggers and queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

## Integration boundary

The worker-thread scheduler and allow-listed worker are included. The standalone API now builds its router from this module's own manager, task-type policy, and authentication; Host no longer injects a queue facade or authentication callback. A remaining migration boundary is the application-specific worker handler registry: the current Host bootstrap still supplies task handlers in-process. That registry must be replaced with versioned HTTP/CLI dispatch before Task Runtime can be marked fully standalone.

The benchmark is owned by `scripts/benchmark.py` and creates only new disposable Task Runtime database/lock files. The repository-level `scripts/benchmark_task_queue.py` remains a compatibility entrypoint.

The module remains `standalone = false` until all module-independence acceptance gates pass. Queue storage, API, authentication, mutation guard, scripts, tests, and SQLite schema are module-owned; however, application-specific worker execution still has an in-process Host handler registry and is not yet an approved external transport. The optional legacy importer remains available for a pre-existing queue store; it is not required for a fresh installation. Cross-platform crash/restart acceptance remains an operational verification item.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `task_runtime.api.create_app()` or `task_runtime.api.create_router()`. Both use the Task Runtime module's own queue manager, task-type policy, and loopback/bearer authentication. Run `python -m task_runtime` to start the standalone HTTP service; it listens on `127.0.0.1:8081` by default and accepts `TASK_RUNTIME_API_HOST` / `TASK_RUNTIME_API_PORT` overrides. `create_task_router()` remains a lower-level test seam; Host does not inject queue or security objects.

## Tests

Run `python -m pytest tests`.


## Host compatibility

The legacy `app.task_manager`, queue-store, lease-manager and control-manager imports now delegate to this module's application/domain/infrastructure APIs. They no longer use the Host-wide SQLite database; Task Runtime owns its queue, leases, checkpoints and events through `TASK_RUNTIME_DB_PATH`.
