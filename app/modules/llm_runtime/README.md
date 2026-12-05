# LLM Runtime module

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

This package contains portable LLM Runtime primitives and the Ollama/OpenAI-compatible inference service: model metadata and hardware-aware context-window selection, provider URL security policies, bounded provider HTTP transport, conservative model-memory estimation, and a JSON CLI bridge. `ollama.py` owns health checks, model inventory/metadata, chat, embeddings, provider selection, runtime diagnostics and inference dispatch.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`.

## Scope

The package's portable APIs are isolated, but the manifest remains `standalone = false` until all module-independence acceptance gates pass: Ollama/OpenAI-compatible health, model inventory/metadata, chat, embeddings, provider selection, runtime diagnostics, context policy, secure transport and usage telemetry are module-owned and import no Host code. Configure it with `llm_runtime.ollama.configure_runtime(settings_provider=..., hardware_provider=..., usage_recorder=...)`; settings and hardware/resource guards are explicit ports, while telemetry is optional. Without required ports, inference fails closed. The Host adapter wires the application's settings, Platform Adapters hardware provider and usage telemetry. Model lifecycle orchestration belongs to Autonomous Engineering; process supervision, application routes and UI are embedding-application concerns rather than LLM Runtime domain dependencies.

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
- `adapters/`: Ollama provider integration and HTTP transport.
- `infrastructure/`: the module-owned SQLite persistence adapter.
- `scripts/`: module-owned Ollama maintenance tools for legacy cleanup and temporary context.
- Root-level Python modules remain compatibility facades for existing imports.
