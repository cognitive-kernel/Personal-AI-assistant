# Self Improvement private ledger

> **Release status:** `standalone = true` in `module.toml`. Linux/Windows clean-copy install and tests, private database/migrations, Host route and legacy-schema integration, review-only GitHub lifecycle, and Sandbox consent/Docker adapter contracts have passed. Full-project acceptance remains deferred until all 17 modules are independent.

A portable, standard-library-only Self Improvement service for governed proposals, Git-based validation, review-only GitHub pull requests, and immutable proposal events. It owns its database path (`SELF_IMPROVEMENT_DB_PATH`), checksummed migration history, transactions, exact schema-drift checks, integrity validation, and fail-closed handling of unknown schemas. This package slice does not import the host or another module. Proposal orchestration, Git-based validation, review-only GitHub PR publication/rollback, and proposal lifecycle are owned by `service.py`; persistence and compare-and-swap transitions are owned by `repository.py`. Sandbox consent is queried through the module-owned HTTP client using `sandbox-consent-status/v1`. Syntax checks and behavioral tests are launched by the module-owned Docker subprocess adapter; it imports no Host or Sandbox implementation. The shared UI shell remains Host-owned. The HTTP route factory is module-owned and optional; UI remains part of the Host shell.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `self_improvement`.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `self_improvement.api.routes.create_self_improvement_router`. The route factory receives the proposal service, authentication dependency and domain exception type as explicit ports; it imports no Host, Sandbox or GitHub implementation. The Host compatibility adapter exposes the module's public service and supplies only the HTTP authentication boundary.

## Tests

Run `python -m pytest tests`.

## Scope

The package owns proposal orchestration, Git worktree validation, GitHub review/rollback PR workflows, persistence, lifecycle transitions, governance, and its optional HTTP route factory. It queries Sandbox consent over local HTTP contract v1 and executes syntax/behavior checks in a digest-pinned, read-only, no-network Docker container with bounded time and output. Container stdout/stderr are drained concurrently under one combined byte cap; exceeding it terminates the process rather than buffering unbounded output. Consent is revalidated while the process runs. It does not import Host or Sandbox code. The manifest remains `standalone = false` until all module-independence acceptance gates pass, including clean-copy install/run, live and unavailable HTTP contract tests, Docker isolation tests, and full CI acceptance. The generic application UI shell remains Host-owned.


## Internal layout

- `domain/`: deterministic patch governance and validation.
- `application/`: proposal lifecycle and Git/GitHub orchestration with injected Sandbox ports.
- `infrastructure/`: private SQLite proposal ledger and repository.
- `api/`: optional HTTP route factory with injected service/authentication ports.
- Root-level modules remain compatibility facades.


## Optional Sandbox integration

Set `SELF_IMPROVEMENT_SANDBOX_API_BASE_URL` (default `http://127.0.0.1:8000`) to the Sandbox API origin. The module reads `GET /api/sandbox/consent` using contract version 1 and refuses execution if consent is revoked, runtime status is false, or the endpoint is unavailable. A bearer token may be supplied through `SANDBOX_API_TOKEN`.

For isolated candidate checks, configure `SELF_IMPROVEMENT_SANDBOX_ENABLED=1`, an absolute Docker executable path through `SELF_IMPROVEMENT_DOCKER_EXECUTABLE` (or `SANDBOX_DOCKER_EXECUTABLE`), and an official Python image pinned by SHA-256 through `SANDBOX_TEST_IMAGE`. Execution is module-owned: no network, read-only workspace, dropped capabilities, no-new-privileges, PID/memory/CPU limits, bounded timeout/output, and periodic consent revalidation. When consent, API, Docker, or image configuration is unavailable, proposal validation remains available but candidate execution fails closed.


## Windows acceptance

The module-owned Windows workflow copies only this package outside the repository checkout, installs the package with its optional HTTP extra, and runs its complete module test directory. Git is supplied by the runner; Docker execution is mocked at the process boundary so the Windows suite verifies command construction, bounded output, timeout, consent revocation, and fail-closed behavior without requiring a privileged Docker daemon.
