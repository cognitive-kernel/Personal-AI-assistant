# Autonomous Engineering primitives

This package contains strict Pydantic request contracts, stable protocol constants, standard-library-only workflow log redaction/root-cause extraction, pure GitHub-job-to-progress projection, evidence-based run-failure selection, a dependency-injected readiness/status projection, standard-library GitHub pull-request preflight with injected command execution, a standard-library fencing/lease ownership contract, pure run-log response assembly with injected redaction/diagnostic callbacks, GitHub workflow history validation/cache with injected transport and diagnostics ports, portable cross-platform file locking, and durable pending-task archive/restore lifecycle.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `engineering_module`.

## Scope

This is not the full Autonomous Engineering module. Portable task-owner/fencing contracts, bounded diagnostics, readiness projection, GitHub PR preflight, run-log/history projections, cross-platform file locking, and pending-task archive/restore are included. State-directory policy, broker protocol/server, checkpoint store, process runner, GitHub/Codex execution adapters, domain persistence, orchestration, routes, UI, scripts and operational docs remain outside this slice and will be migrated in later phases.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `engineering_module.api.routes.build_autonomous_engineering_router`. The route factory receives the application facade resolver, route class, loopback/auth dependency and broker-setup port explicitly; the package does not import the Host facade or broker implementation. The Host adapter supplies these ports while retaining the legacy route-handler exports.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `AUTONOMOUS_ENGINEERING_DB_PATH` (default: `~/.autonomous-engineering/autonomous_engineering.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
