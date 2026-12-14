# Task Runtime

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Standard-library-only durable task queue, event history, lease/fencing, checkpoint, task controls, serialization contracts, and worker-thread scheduler.

## Package layout

- `domain/`: task contracts, status constants, serialization rules, and lease ownership semantics.
- `application/`: task controls, manager facade, runtime scheduler, mutation guard, and worker orchestration.
- `infrastructure/`: private SQLite database, migrations, repositories, OS locking, and legacy import.
- `api/`: standalone versioned HTTP application factory, module-owned queue operations, loopback authentication, and a worker lifecycle that accepts only manifest-declared external HTTP endpoint configuration.
- `scripts/`: module-owned diagnostic and maintenance commands.
- `tests/`: tests owned exclusively by this module.

The former root imports remain compatibility aliases. Implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the package as `task_runtime`. To install the optional HTTP server, run `python -m pip install '.[http]'`.

## Database ownership

The module owns its durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. Event triggers and queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

## Integration boundary

The worker-thread scheduler and allow-listed worker are included. `TaskWorker` accepts module-owned `HTTPTaskEndpoint` configuration and dispatches a versioned request containing task type, task ID, worker identity, lease epoch, payload, and checkpoint. It validates the response envelope and maps unavailable endpoints to retryable failures. `task_runtime.api.start_workers()` owns the worker lifecycle and rejects callable handlers; Host can pass only a JSON-compatible endpoint map declared through `TASK_RUNTIME_TASK_HANDLERS_JSON`. Research answer and plan tasks already use this HTTP boundary. Other task families still use transitional in-process Host adapters and must be moved to module-owned HTTP/CLI endpoints before Task Runtime can be marked fully standalone.

The benchmark is owned by `scripts/benchmark.py` and creates only new disposable Task Runtime database/lock files. The repository-level `scripts/benchmark_task_queue.py` remains a compatibility entrypoint.

The module remains `standalone = false` until all module-independence acceptance gates pass. Queue storage, API, authentication, mutation guard, scripts, tests, and SQLite schema are module-owned. Research execution has been moved to versioned HTTP; Learning, Programming, Sandbox, Experience, Knowledge, Cloud Resources, and remaining task families still have transitional in-process handler registrations. The optional legacy importer remains available for a pre-existing queue store; it is not required for a fresh installation. Cross-platform crash/restart acceptance remains an operational verification item.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `task_runtime.api.create_app()` or `task_runtime.api.create_router()`. Both use the Task Runtime module's own queue manager, task-type policy, and loopback/bearer authentication. Run `python -m task_runtime` to start the standalone HTTP service; it listens on `127.0.0.1:8081` by default and accepts `TASK_RUNTIME_API_HOST` / `TASK_RUNTIME_API_PORT` overrides. `task_runtime.api.start_workers()` and `stop_workers()` own the worker lifecycle. Host may supply only a JSON-compatible mapping of task types to external HTTP endpoint configuration; callable handlers and Host maintenance callbacks are rejected. The configuration contract and environment variables are documented in the `[worker]` section of `module.toml`.

## Tests

Run `python -m pytest tests`.


## Host compatibility

The legacy `app.task_manager`, queue-store, lease-manager and control-manager imports now delegate to this module's application/domain/infrastructure APIs. They no longer use the Host-wide SQLite database; Task Runtime owns its queue, leases, checkpoints and events through `TASK_RUNTIME_DB_PATH`.

## Dedicated worker process (opt-in)

The Host can leave worker execution to a separate Task Runtime process. Set
`TASK_RUNTIME_WORKER_MODE=external` in the Host environment; this suppresses
only the embedded worker lanes and preserves the existing embedded default for
backwards compatibility. Start the dedicated process from the repository root:

```bash
python scripts/run_task_runtime_service.py
```

The service binds to loopback only (default `127.0.0.1:8081`). Configure
`TASK_RUNTIME_SERVICE_HOST` only with a loopback address and
`TASK_RUNTIME_SERVICE_PORT` for the port. The Host and worker service MUST use
the same absolute `TASK_RUNTIME_DB_PATH` and `TASK_RUNTIME_LOCK_PATH`; do not
run them against different queue databases. Both processes must use the same
module API origins and authentication environment variables. Module execution
continues through manifest-declared versioned HTTP endpoints; no Python
callables are transferred between processes.

This is an opt-in process boundary, not yet a complete production supervisor:
deployment automation, health-based restart policy, Windows service registration,
and end-to-end multi-process crash/recovery acceptance remain required before
external mode can become the default.
