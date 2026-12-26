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

The local Windows/Ollama workflow remains available as an optional execution mode. The primary cloud workflow runs on a fresh GitHub-hosted Ubuntu runner and installs Ollama there for each task. It downloads the open-weight `qwen2.5-coder:7b` model (or the explicitly selected Ollama model) and performs inference on the runner CPU. No OpenAI key, paid API subscription, Ollama service on the user's computer, GPU, local account, or persistent self-hosted runner is required.

The repository is public, so standard GitHub-hosted runner compute for this workflow is free under GitHub's public-repository Actions policy. The runner has finite CPU, RAM, disk, execution time, and model context; inference is therefore slower and less capable than a large hosted model, and the model is downloaded again for each fresh runner. GitHub Actions still applies workflow and abuse-prevention limits.

The cloud workflow accepts a single engineering instruction in Persian or another language, inspects the checked-out repository, edits product source/configuration/tests/documentation, runs the project test suite, creates an isolated branch, and opens a review-only pull request. The workflow's short-lived `GITHUB_TOKEN` is withheld from the coding process; only the trusted publication step receives GitHub write permissions. Protected workflow/controller/security paths are rejected before publication. The task is not treated as merged or deployed; a repository owner reviews and merges the PR.

Cloud dispatch uses a machine-owned GitHub App installation identity only; it never falls back to a human `gh auth` session. Local Ollama, the local Runner, the Broker, local checkpoints, and a logged-in desktop user are not prerequisites for cloud execution. Configure these host environment variables:

- `AUTONOMOUS_ENGINEERING_GITHUB_APP_ID`: GitHub App ID.
- `AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID`: installation ID for the repository owner.
- `AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE`: absolute path to the downloaded PEM private key, stored outside the repository.

The host signs a short-lived JWT, requests an installation token from GitHub, caches it in memory, and refreshes it before expiry. The private key, JWT, and installation token are never written to the repository or persisted by this provider. Existing `AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE` and `AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN` overrides remain supported for machine-managed deployments. If neither an explicit token nor complete App credentials are configured, cloud dispatch fails closed with HTTP 503; a human GitHub CLI login is never used as a fallback. Partially configured or invalid App credentials also fail closed.

The App installation must include the target repository and have Actions write permission to dispatch the workflow. The GitHub-hosted workflow uses its own short-lived `GITHUB_TOKEN` to create the branch and pull request; no personal token or API key is stored in the repository.

The provider-neutral Codex adapter remains available for optional authenticated providers, but the default cloud workflow is intentionally pinned to runner-local Ollama and does not read `AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY` or provider secrets. The selected model can be overridden in the task form or with the repository variable `AUTONOMOUS_ENGINEERING_CLOUD_OLLAMA_MODEL`; the default is `qwen2.5-coder:7b`. The context default is 32768 tokens and is capped at that value for the standard runner. An optional `AUTONOMOUS_ENGINEERING_CLOUD_OLLAMA_CONTEXT_LENGTH` variable may lower the context, but values above 32768 are rejected. Ollama cloud features are disabled in the runner to ensure model inference remains local to GitHub's ephemeral machine.
