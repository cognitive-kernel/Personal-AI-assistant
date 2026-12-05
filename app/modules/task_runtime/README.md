# Task Runtime

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Standard-library-only durable task queue, event history, lease/fencing, checkpoint, task controls, serialization contracts, and worker-thread scheduler.

## Package layout

- `domain/`: task contracts, status constants, serialization rules, and lease ownership semantics.
- `application/`: task controls, manager facade, runtime scheduler, mutation guard, and worker orchestration.
- `infrastructure/`: private SQLite database, migrations, repositories, OS locking, and legacy import.
- `api/`: optional HTTP route factory with injected queue, policy, and authentication ports.
- `scripts/`: module-owned diagnostic and maintenance commands.
- `tests/`: tests owned exclusively by this module.

The former root imports remain compatibility aliases. Implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the package as `task_runtime`.

## Database ownership

The module owns its durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. Event triggers and queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

## Integration boundary

The portable allow-listed worker and worker-thread scheduler are included. The Host may inject the application-specific handler registry, queue facade, and usage-metrics context through explicit ports; no handler or metrics implementation is imported by this package. The Host worker adapter uses this module's `TaskContext` and private database for ownership/fencing; it does not open the Learning database.

The benchmark is owned by `scripts/benchmark.py` and creates only new disposable Task Runtime database/lock files. The repository-level `scripts/benchmark_task_queue.py` remains a compatibility entrypoint.

The module remains `standalone = false` until all module-independence acceptance gates pass: its queue, worker, API, mutation guard, scripts, tests, and SQLite schema install and run without Host or another module. The Host compatibility layer delegates to this package and injects only application-specific handlers/telemetry. The optional legacy importer remains available for an actual pre-existing Learning queue store; it is not required for a fresh installation. Cross-platform crash/restart acceptance remains an operational verification item, not a package dependency.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `task_runtime.api.routes.create_task_router`. The router receives queue operations, feature-managed task types, optional linked-learning cancellation, error types, and authentication as explicit ports. It does not import Host or feature modules.

## Tests

Run `python -m pytest tests`.


## Host compatibility

The legacy `app.task_manager`, queue-store, lease-manager and control-manager imports now delegate to this module's application/domain/infrastructure APIs. They no longer use the Host-wide SQLite database; Task Runtime owns its queue, leases, checkpoints and events through `TASK_RUNTIME_DB_PATH`.
