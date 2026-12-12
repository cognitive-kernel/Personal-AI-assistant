# Task Runtime

> **Release status:** `standalone = false`. The package core is designed to install and run independently, but the application still registers a limited set of task handlers and maintenance callbacks in-process from the Host. Keep this flag false until those handlers move to owner-module HTTP/CLI endpoints and the integration gates pass.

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

Core package:

```powershell
python -m pip install .
```

Import the package as `task_runtime`. The distribution name is `portable-task-runtime-contracts`.

Optional HTTP server:

```powershell
python -m pip install ".[http]"
python -m task_runtime
```

The `task-runtime` console script is also installed and requires the `http` extra.

## Database ownership

The module owns its durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. Event triggers and queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

## Integration boundary

The package core has no Host imports and no mandatory third-party runtime dependencies. The worker-thread scheduler accepts an injected worker factory; the standalone worker service accepts only a JSON-compatible endpoint map declared through `TASK_RUNTIME_TASK_HANDLERS_JSON`, rejects callable handlers, and owns its worker lifecycle.

The Host is the composition root and imports Task Runtime through compatibility adapters. Current module-owned HTTP task dispatch is used for:

- Research answer and plan
- Learning practical assessment
- Programming assistance
- Cloud Resources discovery
- Sandbox Python and language execution
- Experience tests

The following registrations still use transitional in-process Host adapters and block final standalone acceptance:

- Learning job, curriculum, candidate review, sandbox review
- Knowledge validation and Learning knowledge-graph review
- Factual claim verification
- Host maintenance callbacks for Learning runtime maintenance and sandbox language-runner cleanup

These handlers must move to versioned HTTP/CLI endpoints owned by their respective modules. Task Runtime must not import those modules or their Host implementations to execute them. The Host may continue to compose the modules through public contracts.

## Optional HTTP API

Install `python -m pip install ".[http]"` to use `task_runtime.api.create_app()` or `task_runtime.api.create_router()`. Both use the Task Runtime module's own queue manager, task-type policy, and loopback/bearer authentication. The server listens on `127.0.0.1:8081` by default and accepts `TASK_RUNTIME_API_HOST` / `TASK_RUNTIME_API_PORT` overrides. `task_runtime.api.start_workers()` and `stop_workers()` own the worker lifecycle. Host may supply only a JSON-compatible mapping of task types to external HTTP endpoint configuration; callable handlers and Host maintenance callbacks are rejected. The configuration contract and environment variables are documented in the `[worker]` section of `module.toml`.

## Tests

Run `python -m pip install ".[test]"` followed by `python -m pytest tests`. The core package can be installed with `--no-deps` and imported without FastAPI, Pydantic, Uvicorn, or the Host package.

## Host compatibility

The legacy `app.task_manager`, queue-store, lease-manager and control-manager imports delegate to this module's application/domain/infrastructure APIs. They no longer use the Host-wide SQLite database; Task Runtime owns its queue, leases, checkpoints and events through `TASK_RUNTIME_DB_PATH`.
