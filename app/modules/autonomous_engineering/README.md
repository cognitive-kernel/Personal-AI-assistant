# Autonomous Engineering primitives

Portable request contracts, progress/readiness projections, GitHub preflight, run history and log safety, task ownership, cross-platform locking, pending-task lifecycle, and optional HTTP route factories.

## Package layout

- `domain/`: request contracts and task-owner/fencing contracts.
- `application/`: application services, Ollama status diagnostics, asynchronous model-pull orchestration, PR preflight, progress/readiness projections, run diagnostics/history/log assembly, and pending-task lifecycle.
- `infrastructure/`: private SQLite lifecycle, durable state directory, broker/store, checkpoint/dispatch/execution locks, native migration and recovery.
- `adapters/`: native runner/transport and platform-specific broker adapters.
- `scripts/windows/`: Windows PowerShell state-owner module and its workflow entrypoint, packaged with the module.
- `api/`: optional route factories that receive Host facade, authentication, and runtime ports explicitly.
- `tests/`: tests owned exclusively by this package.

Former root import paths remain compatibility aliases; implementations live in their responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. The package requires `pydantic>=2` and `psutil>=5.9`; the optional `http` extra adds FastAPI. Import from `engineering_module`.

## Current migration boundary

This is not yet the full Autonomous Engineering module. Core state-directory policy, broker protocol/server, broker provisioning and health verification, checkpoint/dispatch/execution locks, state store, native migration/recovery, and native runner/transport now live inside this package. The Autonomous Engineering HTML/CSS/JavaScript bundle is owned by `assets/ui/` and is served by a thin Host mount only when the main dashboard menu opens `/autonomous-engineering`. High-level orchestration, GitHub/Codex integrations, the remaining Ollama runtime operations, and Host lifecycle wiring still need to move behind module-owned ports before this package can be marked standalone. Ollama status diagnostics and model-pull orchestration are now module-owned; the Host injects only its configured endpoint provider.

The package owns its SQLite path through `AUTONOMOUS_ENGINEERING_DB_PATH` (default: `~/.autonomous-engineering/autonomous_engineering.sqlite3`). Its local adapter owns connection lifecycle, transactions, checksummed migration history, and fail-closed schema validation. It does not import the Storage module or Host database code.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `engineering_module.api.routes.build_autonomous_engineering_router`. The route factory receives facade, authentication, and broker-setup ports explicitly; the package does not import the Host facade or broker implementation.

## Tests

Run `python -m pytest tests`.


## Windows workflow script

The PowerShell state-owner module and manual-task persistence entrypoint live in `scripts/windows/`. The repository workflow invokes the module-owned path directly; the scripts keep their relative module import local to this directory.


## Ollama integration

Ollama status diagnostics and asynchronous model downloads are owned by this package under `application/`. The module's local metadata adapter lives under `adapters/`; it does not import LLM Runtime. The Host adapter injects the configured, loopback-validated Ollama endpoint provider. Standalone consumers can use the module's own loopback-only `OLLAMA_BASE_URL` default or provide an endpoint provider through the Host boundary.
