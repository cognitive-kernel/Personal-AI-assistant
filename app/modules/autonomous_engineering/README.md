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


## Model providers and cloud execution

The local Windows/Ollama workflow remains available as an optional execution mode. A separate GitHub-hosted workflow, .github/workflows/autonomous-engineering-cloud.yml, runs on ephemeral Ubuntu runners and does not require the user's machine, OS account, group, GPU, local Ollama service, or persistent self-hosted runner.

The cloud workflow accepts a single engineering instruction in Persian or another language, inspects the checked-out repository, edits product source/configuration/tests/documentation, runs the project test suite, creates an isolated branch, and opens a review-only pull request. The workflow token is withheld from the Codex process; only the trusted publication step receives GitHub write permissions. Protected workflow/controller/security paths are rejected before publication. The task is not treated as merged or deployed; a repository owner reviews and merges the PR.

Provider configuration for cloud execution can now be managed from the Persian Autonomous Engineering dashboard through the dedicated cloud-provider settings form. The module stores endpoint, protocol, model, and context length as GitHub repository Actions variables; it writes the API key directly to the GitHub Actions secret AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY using standard input. The API never reads or returns the secret value; it reports only whether the secret exists. Saving these settings can use a rotating GitHub App installation token through AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE or AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN; this service identity needs repository Actions-variable/secret permissions. If no app token is configured, the existing authenticated GitHub CLI is used. The cloud task itself still runs on GitHub-hosted runners and does not use the local user, group, GPU, or Ollama.

For direct repository administration or recovery, the corresponding GitHub settings remain:

- Repository Actions secret AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY: API key for the selected hosted model provider.
- Repository variable AUTONOMOUS_ENGINEERING_MODEL: default model identifier; the dashboard cloud-task form and workflow dispatch can override it per task.
- Repository variable AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL: optional HTTPS OpenAI-compatible API base URL; defaults to https://api.openai.com/v1.
- Repository variable AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API: responses or chat; defaults to responses.
- Repository variable AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH: context window supported by the selected model; the workflow input can override it.

The provider adapter validates remote HTTPS endpoints, rejects embedded credentials, and references the API key only by environment-variable name. The API key value is injected from Actions Secrets only into a loopback streaming proxy. The proxy adds the Authorization header upstream; the Codex process and its shell/tool subprocesses receive a sanitized environment without provider or GitHub credentials. The key is never written to the repository, Codex configuration, command arguments, or tool environment. The cloud workflow runs the coding process as a dedicated unprivileged OS identity, removes GitHub/Actions/runner and secret-like environment variables, and keeps the provider proxy in the separate trusted workflow process. Before review and publication, the controller restores trusted Git metadata and disables repository hooks so agent-controlled Git configuration cannot execute during token-bearing publication. Any OpenAI-compatible service that implements the selected Responses or Chat Completions protocol can be configured; model capability and context limits remain provider-dependent.

The standalone package owns provider-neutral Codex configuration and validation. The GitHub workflow is a thin trusted controller adapter for hosted execution. The existing Ollama-based self-hosted workflow remains unchanged as the optional local mode.
