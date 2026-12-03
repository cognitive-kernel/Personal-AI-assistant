# Self Improvement private ledger

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

A portable, standard-library-only Self Improvement service for governed proposals, Git-based validation, review-only GitHub pull requests, and immutable proposal events. It owns its database path (`SELF_IMPROVEMENT_DB_PATH`), checksummed migration history, transactions, exact schema-drift checks, integrity validation, and fail-closed handling of unknown schemas. This package slice does not import the host or another module. Proposal orchestration, Git-based validation, review-only GitHub PR publication/rollback, and proposal lifecycle are owned by `service.py`; persistence and compare-and-swap transitions are owned by `repository.py`. Sandbox consent, configuration, syntax checks, and behavioral test execution are injected through `configure_runtime`; the module imports no Host or Sandbox implementation. The shared UI shell remains Host-owned. The HTTP route factory is module-owned and optional; UI remains part of the Host shell.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `self_improvement`.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `self_improvement.api.routes.create_self_improvement_router`. The route factory receives the proposal service, authentication dependency and domain exception type as explicit ports; it imports no Host, Sandbox or GitHub implementation. The Host compatibility adapter composes the existing service and loopback authentication.

## Tests

Run `python -m pytest tests`.

## Scope

The package now owns proposal orchestration, Git worktree validation, GitHub review/rollback PR workflows, persistence, lifecycle transitions, governance, and its optional HTTP route factory. Sandbox consent and execution are injected through `configure_runtime`; no Host or Sandbox code is imported. The manifest remains `standalone = false` until all module-independence acceptance gates pass: the package installs and validates proposals without Host or Sandbox imports, owns its private database, and fails closed when optional Sandbox execution ports are not configured. The generic application UI shell remains Host-owned.


## Internal layout

- `domain/`: deterministic patch governance and validation.
- `application/`: proposal lifecycle and Git/GitHub orchestration with injected Sandbox ports.
- `infrastructure/`: private SQLite proposal ledger and repository.
- `api/`: optional HTTP route factory with injected service/authentication ports.
- Root-level modules remain compatibility facades.
