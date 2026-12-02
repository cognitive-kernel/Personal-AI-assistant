# Autonomous Engineering primitives

Portable request contracts, progress/readiness projections, GitHub preflight, run history and log safety, task ownership, cross-platform locking, pending-task lifecycle, and optional HTTP route factories.

## Package layout

- `domain/`: request contracts and task-owner/fencing contracts.
- `application/`: PR preflight, progress/readiness projections, run diagnostics/history/log assembly, and pending-task lifecycle.
- `infrastructure/`: private SQLite migration lifecycle and portable file locking.
- `api/`: optional route factories that receive Host facade, authentication, and runtime ports explicitly.
- `tests/`: tests owned exclusively by this package.

Former root import paths remain compatibility aliases; implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import from `engineering_module`.

## Current migration boundary

This is not yet the full Autonomous Engineering module. State-directory policy, broker protocol/server, checkpoint store, process runner, GitHub/Codex execution adapters, domain persistence, orchestration, full routes/UI, scripts, and operational documentation remain in the Host and must be migrated before the module is considered standalone.

The package owns its SQLite path through `AUTONOMOUS_ENGINEERING_DB_PATH` (default: `~/.autonomous-engineering/autonomous_engineering.sqlite3`). Its local adapter owns connection lifecycle, transactions, checksummed migration history, and fail-closed schema validation. It does not import the Storage module or Host database code.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `engineering_module.api.routes.build_autonomous_engineering_router`. The route factory receives facade, authentication, and broker-setup ports explicitly; the package does not import the Host facade or broker implementation.

## Tests

Run `python -m pytest tests`.
