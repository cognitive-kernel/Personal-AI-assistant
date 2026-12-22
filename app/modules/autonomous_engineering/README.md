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

## Standalone acceptance

**Release status: `standalone = true`.** The package owns its orchestration, workflow and PR preflight, GitHub/Codex adapters, run diagnostics/history, pending-task lifecycle, durable broker/state store, native migration/recovery, Ollama status/model-pull services, API routes, and UI assets. The Host is a composition adapter only: it mounts the public router/UI, supplies explicit status providers and broker setup, and registers the versioned task-execution endpoint from `module.toml`. Task execution is dispatched over the Task Runtime HTTP contract; Host does not inject TaskContext or business-logic callbacks into the module.

The module package has passed isolated clean-install and owned tests on Linux/Windows, Host router/bootstrap and lifecycle integration tests on Linux/Windows, and the repository module/dependency/security audits.

The package owns its SQLite path through `AUTONOMOUS_ENGINEERING_DB_PATH` (default: `~/.autonomous-engineering/autonomous_engineering.sqlite3`). Its local adapter owns connection lifecycle, transactions, checksummed migration history, and fail-closed schema validation. It does not import the Storage module or Host database code.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `engineering_module.api.routes.build_autonomous_engineering_router`. The route factory receives a dependency resolver, authentication, status providers, and broker-setup ports explicitly; the package does not import the Host facade or broker implementation. The Host bootstrap supplies its broker and diagnostic providers through `engineering_module.api.host_adapter.configure_host_composition`; it must not mutate private module globals.

## Tests

Run `python -m pytest tests`.


## Windows workflow script

The PowerShell state-owner module and manual-task persistence entrypoint live in `scripts/windows/`. The repository workflow invokes the module-owned path directly; the scripts keep their relative module import local to this directory.


## Ollama integration

Ollama status diagnostics and asynchronous model downloads are owned by this package under `application/`. The module's local metadata adapter lives under `adapters/`; it does not import LLM Runtime. The Host adapter injects the configured, loopback-validated Ollama endpoint provider. Standalone consumers can use the module's own loopback-only `OLLAMA_BASE_URL` default or provide an endpoint provider through the Host boundary.

## Project-wide engineering and Git delivery boundary

The installed package owns the engineering task lifecycle, workspace execution, checkpoint/recovery, Codex invocation, GitHub preflight, and PR validation logic. The repository workflow is a trusted host/controller adapter: it provisions the execution environment, supplies a bounded user task, owns the GitHub publication token, creates the isolated task branch and PR, and runs exact-head checks. The Codex process receives workspace-scoped execution only; it cannot publish directly to GitHub or merge changes.

A task may change any tracked product code or project configuration required by the user's request, including tests, documentation, scripts, packaging/build manifests, dependency declarations, and lockfiles. Each such change must be justified and validated. Workflow definitions, repository security/branch rules, secrets, release/deployment controls, trusted controller code, agent queue/checkpoint controls, real databases, and user data remain protected from task self-modification. Changes to those control-plane boundaries require a separate owner-authored review.


## Model provider and execution portability

Codex model routing is provider-neutral. The default remains the optional local Ollama adapter; a hosted runner can select an OpenAI-compatible provider without probing local Ollama or runner hardware.

Configure these variables in the trusted execution environment:

- AUTONOMOUS_ENGINEERING_PROVIDER: provider ID; defaults to ollama-local.
- AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL: required for remote providers; remote endpoints must use HTTPS.
- AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API: responses (default) or chat, according to the provider API.
- AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV: name of the environment variable containing the API key; defaults to OPENAI_API_KEY. Inject the secret through the runner secret manager; never commit its value.
- AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH: positive context-window size verified for the selected model.

The provider adapter validates endpoint syntax, rejects credentials embedded in URLs, requires HTTPS for remote endpoints, and restricts Ollama to loopback. Windows-only sandbox settings are applied only on Windows.

Execution limitation: this provider abstraction does not yet switch the production workflow from its current self-hosted Windows runner. Hosted execution still requires a separately reviewed controller/workflow and durable state backend. The existing trusted workflow and state-owner boundary are not silently replaced by this change.
