# LLM Runtime primitives module

This package contains portable LLM Runtime primitives and the Ollama/OpenAI-compatible inference service: model metadata and hardware-aware context-window selection, provider URL security policies, bounded provider HTTP transport, conservative model-memory estimation, and a JSON CLI bridge. `ollama.py` owns health checks, model inventory/metadata, chat, embeddings, provider selection, runtime diagnostics and inference dispatch.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`.

## Scope

The Ollama/OpenAI-compatible provider orchestration now lives in this package and imports no Host or sibling-module implementation. Configure it with `llm_runtime.ollama.configure_runtime(settings_provider=..., hardware_provider=..., usage_recorder=...)`; settings, live hardware/resource guards and optional cost-aware telemetry are explicit ports. Without these ports, inference fails closed. The Host adapter wires the application's settings, Platform Adapters hardware provider and usage telemetry. Model lifecycle operations, process control, application routes and UI remain Host-owned and are the remaining LLM Runtime migration scope.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LLM_RUNTIME_DB_PATH` (default: `~/.llm-runtime/llm_runtime.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed handling of untracked schema objects, exact schema-drift checks, and integrity/foreign-key validation. It deliberately does not import the Storage module or any Host database code.

Model usage telemetry has a module-owned repository and checksummed schema migration version 1. Task IDs are stored as external correlation identifiers with no foreign key to another module's database. The packaging test initializes the private database and records/reads numeric usage without Host dependencies. Model cost estimation remains an optional host-supplied value; standalone use reports unknown cost unless an estimate is explicitly provided.


## Usage telemetry

`usage_metrics.py` records bounded numeric token/duration metadata in the LLM Runtime database. It never stores prompt or completion text. Callers can bind telemetry to a context-local task or supply an explicit external task ID. `list_usage_events()` accepts task IDs as correlation values and never joins or attaches the Task Runtime/Learning database.


## Cost estimation

`cost_estimation.py` validates explicit administrator-supplied model cost/energy profiles and estimates cost only when rates are configured. Unknown or invalid rates remain unknown; the module does not infer or invent provider pricing. Learning's model-selection adapter reuses this public estimator.
