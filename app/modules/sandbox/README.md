# Sandbox runner module

Portable bounded container execution and cleanup primitives. The runner uses digest-pinned images, no network, read-only source mounts where applicable, bounded stdin/output/timeouts, and fails closed when Docker is unavailable. It does not fall back to host execution.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `sandbox_runner`. The public package exports both the bounded runner APIs and the module-owned `get_consent`, `grant_consent`, `revoke_consent`, and `is_enabled` consent APIs.

## External service

Docker Engine/CLI is optional for importing and testing. It is required only to execute container workloads. No Python runtime dependencies are required.

## Scope

This is the execution-engine slice only. Consent persistence and audit history are now owned by this package. Task handlers, task ownership, routes, UI, learning practical assessments, and host policy wiring remain outside this package and will be migrated separately.

## Tests

Run `python -m pytest tests`. Tests use mocked Docker subprocesses and do not require a Docker daemon.


## Private database foundation

This module owns its SQLite database path through `SANDBOX_DB_PATH` (default: `~/.sandbox/sandbox.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

Execution consent state and audit events now use this module's own checksummed migration and database. Task execution records, leases, checkpoints, and other domain persistence remain to be migrated before the full Sandbox persistence boundary is complete.


## Independent execution consent

`consent.py` owns the opt-in execution-consent state and append-only grant/revoke audit events in the `SANDBOX_DB_PATH` database. It fails closed if its private store is unavailable. The legacy Settings consent tables are removed by Settings migration 6 after any active consent and audit history have been copied and validated through independent SQLite connections.
