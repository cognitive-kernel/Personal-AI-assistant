# Sandbox runner module

Portable bounded container execution and cleanup primitives. The runner uses digest-pinned images, no network, read-only source mounts where applicable, bounded stdin/output/timeouts, and fails closed when Docker is unavailable. It does not fall back to host execution.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `sandbox_runner`. Install the optional HTTP API dependency with `python -m pip install '.[http]'`; the core runner has no Python runtime dependencies. The public package exports the bounded runner APIs, consent APIs and portable task handler.

## External service

Docker Engine/CLI is optional for importing and testing. It is required only to execute container workloads. No Python runtime dependencies are required.

## Scope

The package owns the execution engine, consent persistence/audit history, task-handler factory, orphan cleanup contract and FastAPI route factory. Task ownership/control and task queue operations are injected structural ports; optional Learning practical grading is supplied through a dedicated adapter. The package imports no Host, Task Runtime or Learning code.

## Tests

Run `python -m pytest tests`. Tests use mocked Docker subprocesses and do not require a Docker daemon.


## Private database foundation

This module owns its SQLite database path through `SANDBOX_DB_PATH` (default: `~/.sandbox/sandbox.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

Execution consent state and audit events now use this module's own checksummed migration and database. Task execution records, leases, checkpoints, and other domain persistence remain to be migrated before the full Sandbox persistence boundary is complete.


## Independent execution consent

`consent.py` owns the opt-in execution-consent state and append-only grant/revoke audit events in the `SANDBOX_DB_PATH` database. It fails closed if its private store is unavailable. The legacy Settings consent tables are removed by Settings migration 6 after any active consent and audit history have been copied and validated through independent SQLite connections.


## JavaScript runtime

The JavaScript sandbox accepts only official Node.js 22 images pinned by SHA-256 digest. Other Node.js major versions are rejected so local and CI execution use the same runtime major.


## Internal layout

- `application/`: execution-consent and task-handler services.
- `adapters/`: bounded Docker execution and cleanup primitives.
- `infrastructure/`: the private SQLite consent/audit database.
- `api/`: optional FastAPI route factory with injected queue and authentication ports.
- Root-level modules remain compatibility facades.


## Optional standalone HTTP service

The core package has no mandatory Python dependencies. Install the HTTP API with `python -m pip install '.[http]'`, or install the standalone server with `python -m pip install '.[server]'`.

Run `sandbox-server` or `python -m sandbox_runner`. The standalone service binds only to a loopback IP address (default `127.0.0.1:8015`); non-loopback binding is rejected. Configure an optional bearer token with `SANDBOX_API_TOKEN`.

Run module tests with `python -m pip install '.[test]'` and `python -m pytest -q tests`.

## Module-owned cleanup lifecycle

The Sandbox module owns periodic terminal-container cleanup in
`application/lifecycle.py`. The first cleanup pass runs immediately, then repeats
at the configured interval (60 seconds by default). A cleanup failure is logged
and retried on the next interval; it does not terminate the maintenance thread.
The standalone FastAPI application's lifespan starts and stops this lifecycle.

When composed inside the Host, `SANDBOX_MAINTENANCE_MODE=embedded` (the default)
lets Host startup start the Sandbox-owned lifecycle and Host shutdown stop it.
Set `SANDBOX_MAINTENANCE_MODE=external` when a separate Sandbox service process
owns cleanup, so the Host does not start a second scheduler. Do not run both
owners for the same Sandbox/Task Runtime stores.

The lifecycle is module-owned, but deployment-level supervision and cross-process
crash/restart acceptance remain separate release gates.
