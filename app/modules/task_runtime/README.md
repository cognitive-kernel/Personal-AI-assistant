# Task Runtime

> **Release status:** `standalone = true`. Linux/Windows clean install, Host lifecycle and external-mode contracts, cross-process recovery, direct consumer integration, and CI acceptance have passed. Embedded mode remains a backwards-compatible deployment choice; it does not create a Host dependency inside the module.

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

Run `python -m pip install .` from this directory. Import the package as `task_runtime`. To install the optional HTTP server and worker service, run `python -m pip install '.[http]'`.

## Database ownership

The module owns its durable queue, event history, retry/schedule metadata, lease owner, fencing epoch, checkpoints, and task-control operations in its private SQLite database. The database path is controlled by `TASK_RUNTIME_DB_PATH` (default: `~/.task-runtime/task_runtime.sqlite3`). Call `initialize_task_store()` before queue operations. The module owns its checksummed migration history, connection lifecycle, and queue/event schema. Event triggers and queue foreign keys remain inside this database.

The package exposes `import_legacy_learning_database(path)` for a one-time, idempotent, non-destructive copy of legacy queue and event rows. It uses separate read-only source and private target connections (never `ATTACH`), preserves IDs/timestamps/checkpoints/lease epochs, verifies row equality, and refuses conflicting target records. Legacy writers must be quiesced before import; the source is never modified.

## Integration boundary

The worker-thread scheduler includes a module-owned supervisor that detects unexpectedly exited worker threads and restarts them with bounded exponential backoff (up to 30 seconds). Its health state includes the supervisor and every configured worker. This supervises threads inside one Task Runtime process. The module-owned `task-runtime-supervisor` command supervises the external worker OS process when external mode is deployed.

The worker-thread scheduler and allow-listed worker are included. `TaskWorker` accepts module-owned `HTTPTaskEndpoint` configuration and dispatches a versioned request containing task type, task ID, worker identity, lease epoch, payload, and checkpoint. It validates the response envelope and maps unavailable endpoints to retryable failures. `task_runtime.api.start_workers()` owns the worker lifecycle and rejects callable handlers; Host composition may pass only a JSON-compatible endpoint map discovered from module manifests. Active task families use versioned HTTP endpoints; no Python task-handler callable is passed to Task Runtime.

The benchmark is owned by `scripts/benchmark.py` and creates only new disposable Task Runtime database/lock files. The repository-level `scripts/benchmark_task_queue.py` remains a compatibility entrypoint.

The module remains `standalone = false` until all module-independence acceptance gates pass. Queue storage, API, authentication, mutation guard, scripts, tests, and SQLite schema are module-owned. Task Runtime owns the worker scheduler and start/stop lifecycle; Host composition currently selects the embedded or external mode and supplies only manifest-derived HTTP endpoint configuration. Embedded mode remains the backwards-compatible default. Periodic maintenance is owned by the relevant modules: Learning (PR #977), Knowledge (main commit `82f3adf`), AI Learning (PR #979), and Sandbox (PR #975). Host only composes their public lifecycle APIs; it no longer schedules those maintenance loops itself. The optional legacy importer remains available for a pre-existing queue store; it is not required for a fresh installation. Cross-platform crash/restart acceptance remains an operational verification item.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `task_runtime.api.create_app()` or `task_runtime.api.create_router()`. Both use the Task Runtime module's own queue manager, task-type policy, and loopback/bearer authentication. Run `python -m task_runtime` to start the standalone HTTP API; it listens on `127.0.0.1:8081` by default and accepts `TASK_RUNTIME_API_HOST` / `TASK_RUNTIME_API_PORT` overrides.

## Dedicated worker process (opt-in)

The Host may leave worker execution to a separate Task Runtime process by setting `TASK_RUNTIME_WORKER_MODE=external`. This suppresses only embedded worker lanes; embedded mode remains the default for backwards compatibility.

Install the Task Runtime distribution with its HTTP extra in the worker environment, then configure the worker process with:

- `TASK_RUNTIME_TASK_LANES_JSON`: versioned lane configuration; or `TASK_RUNTIME_TASK_HANDLERS_JSON`: a task-type-to-HTTP-endpoint mapping.
- `TASK_RUNTIME_DB_PATH` and `TASK_RUNTIME_LOCK_PATH`: the same absolute paths used by the Host.
- Module API origins and the corresponding token environment variables.
- Optional `TASK_RUNTIME_SERVICE_HOST` (loopback only, default `127.0.0.1`), `TASK_RUNTIME_SERVICE_PORT` (default `8081`), and worker count/poll/lease settings.

Start the worker service with the module-owned `task-runtime-worker` console entrypoint. It reads only the explicit JSON endpoint configuration and Task Runtime settings; it does not import the Host, inspect sibling module packages, or discover task handlers itself. The repository-level `python scripts/run_external_workers.py` command remains a compatibility wrapper and requires the Task Runtime distribution to be installed in the active environment.

The Host and worker service MUST use the same absolute queue database and lock paths; do not run them against different queue databases. Module execution continues through manifest-declared versioned HTTP endpoints; no Python callables are transferred between processes.

The module-owned `task-runtime-supervisor` command starts the external worker process and monitors its loopback-only `/api/tasks/health` endpoint. It sends the optional `TASK_RUNTIME_API_TOKEN`, verifies the process-level supervisor/maintenance health contract, restarts an exited or unhealthy process with bounded exponential backoff, enforces a restart budget, requests graceful shutdown, and force-reaps the child after the shutdown timeout. Individual worker-thread failures remain the responsibility of the in-process thread supervisor and do not trigger an unnecessary whole-process restart while that supervisor is healthy.

Supervisor settings:

- `TASK_RUNTIME_SUPERVISOR_PROBE_INTERVAL` (default 1 second)
- `TASK_RUNTIME_SUPERVISOR_STARTUP_TIMEOUT` (default 30 seconds)
- `TASK_RUNTIME_SUPERVISOR_SHUTDOWN_TIMEOUT` (default 15 seconds)
- `TASK_RUNTIME_SUPERVISOR_RESTART_INITIAL_DELAY` (default 1 second)
- `TASK_RUNTIME_SUPERVISOR_RESTART_MAX_DELAY` (default 30 seconds)
- `TASK_RUNTIME_SUPERVISOR_MAX_RESTARTS` (default 10; 0 means unlimited)
- `TASK_RUNTIME_SUPERVISOR_FAILURE_THRESHOLD` (default 3 consecutive failed health probes)

Install the HTTP extra first with `python -m pip install '.[http]'`, then run `task-runtime-supervisor` in the worker environment instead of launching `task-runtime-worker` directly. The supervisor and worker use the same explicit Task Runtime environment and database/lock paths.

This closes the module-owned process restart and external health-probe implementation gap. Deployment automation and Windows service registration remain deployment-level follow-up work before external mode becomes the default; they are not package-independence blockers. Cross-process crash/restart, lease recovery and checkpoint fencing are covered by Linux/Windows process tests.
