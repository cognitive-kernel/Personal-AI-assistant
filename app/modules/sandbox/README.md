# Sandbox runner module

Portable bounded container execution and cleanup primitives. The runner uses digest-pinned images, no network, read-only source mounts where applicable, bounded stdin/output/timeouts, and fails closed when Docker is unavailable. It does not fall back to host execution.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `sandbox_runner`. FastAPI is declared for the optional HTTP API. The public package exports the bounded runner APIs and module-owned consent APIs.

## External service

Docker Engine/CLI is optional for importing and testing. It is required only to execute container workloads. No Python runtime dependencies are required.

## Scope

The package owns the execution engine, consent persistence/audit history, and a FastAPI route factory. The route factory receives consent, runtime configuration, task submission and authentication through injected ports; it imports no Host or Task Runtime code. The task handler and Learning practical-assessment integration remain Host adapters and are not yet fully portable.

## Tests

Run `python -m pytest tests`. Tests use mocked Docker subprocesses and do not require a Docker daemon.


## Private database foundation

This module owns its SQLite database path through `SANDBOX_DB_PATH` (default: `~/.sandbox/sandbox.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

Execution consent state and audit events now use this module's own checksummed migration and database. Task execution records, leases, checkpoints, and other domain persistence remain to be migrated before the full Sandbox persistence boundary is complete.


## Independent execution consent

`consent.py` owns the opt-in execution-consent state and append-only grant/revoke audit events in the `SANDBOX_DB_PATH` database. It fails closed if its private store is unavailable. The legacy Settings consent tables are removed by Settings migration 6 after any active consent and audit history have been copied and validated through independent SQLite connections.
