# LLM Runtime module

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

This package contains portable LLM Runtime primitives and the Ollama/OpenAI-compatible inference service: model metadata and hardware-aware context-window selection, provider URL security policies, bounded provider HTTP transport, conservative model-memory estimation, and a JSON CLI bridge. `ollama.py` owns health checks, model inventory/metadata, chat, embeddings, provider selection, runtime diagnostics and inference dispatch.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`. Install `.[hardware]` to enable optional `psutil` resource metrics; inference fails closed when safe resource telemetry cannot be established.

## Scope

The module owns its Ollama/OpenAI-compatible transport, resource guard, hardware discovery, and numeric usage telemetry. Configure it with `llm_runtime.ollama.configure_runtime(settings={...})` using plain data, or use the module's environment defaults (`LLM_RUNTIME_*`). The Host may pass a settings snapshot at startup and after settings changes; it does not inject callbacks, Platform Adapters code, or Host telemetry. If optional `psutil` metrics are unavailable, health and model inventory remain available while inference fails closed with a bounded error. Model lifecycle orchestration belongs to Autonomous Engineering; process supervision and application UI remain embedding-application concerns.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LLM_RUNTIME_DB_PATH` (default: `~/.llm-runtime/llm_runtime.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed handling of untracked schema objects, exact schema-drift checks, and integrity/foreign-key validation. It deliberately does not import the Storage module or any Host database code.

Model usage telemetry has a module-owned repository and checksummed schema migration version 1. Task IDs are stored as external correlation identifiers with no foreign key to another module's database. The packaging test initializes the private database and records/reads numeric usage without Host dependencies. Model cost estimation remains an optional host-supplied value; standalone use reports unknown cost unless an estimate is explicitly provided.


## Usage telemetry

`usage_metrics.py` records bounded numeric token/duration metadata in the LLM Runtime database. It never stores prompt or completion text. Callers can bind telemetry to a context-local task or supply an explicit external task ID. `list_usage_events()` accepts task IDs as correlation values and never joins or attaches the Task Runtime/Learning database.


## Cost estimation

`cost_estimation.py` validates explicit administrator-supplied model cost/energy profiles and estimates cost only when rates are configured. Unknown or invalid rates remain unknown; the module does not infer or invent provider pricing. Learning's model-selection adapter reuses this public estimator.


## Internal layout

- `domain/`: URL validation, model metadata and cost-estimation policies.
- `application/`: model-memory planning and usage metrics.
- `adapters/`: Ollama provider integration, HTTP transport, and module-owned hardware adapters.
- `api/`: versioned FastAPI service, request contracts, and loopback/bearer security.
- `infrastructure/`: the module-owned SQLite persistence adapter.
- `scripts/`: module-owned Ollama maintenance tools for legacy cleanup and temporary context.
- Root-level Python modules remain compatibility facades for existing imports.


## Standalone HTTP service

Install `python -m pip install '.[server]'` and run `portable-llm-runtime`. The service binds to `127.0.0.1:8014` by default and exposes the versioned contract at `/api/llm/v1` (health, models, model details, chat, embeddings, and runtime diagnostics). Remote binding requires `LLM_RUNTIME_ALLOW_REMOTE=1` and a bearer token of at least 32 characters in `LLM_RUNTIME_API_TOKEN`; remote API requests are checked by the module-owned security boundary. The Host may mount the same router or launch the standalone process; other modules should use this HTTP contract rather than importing LLM Runtime internals.
