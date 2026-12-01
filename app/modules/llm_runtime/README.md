# LLM Runtime primitives module

This package contains independent, standard-library-only LLM runtime primitives: model metadata and hardware-aware context-window selection, provider URL security policies, bounded provider HTTP transport with injected resource guards/inference locks, conservative model-memory estimation, and a JSON CLI bridge.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`.

## Scope

This is not the complete LLM Runtime module. The Host-facing Ollama orchestration, model lifecycle, provider configuration, hardware discovery, process control, routes, and UI remain for subsequent migration phases. The bounded HTTP transport and URL security primitives are portable and do not import Host code. The context selector itself has no Host or sibling-module imports.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LLM_RUNTIME_DB_PATH` (default: `~/.llm-runtime/llm_runtime.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed handling of untracked schema objects, exact schema-drift checks, and integrity/foreign-key validation. It deliberately does not import the Storage module or any Host database code.

Model usage telemetry has a module-owned repository and checksummed schema migration version 1. Task IDs are stored as external correlation identifiers with no foreign key to another module's database. The packaging test initializes the private database and records/reads numeric usage without Host dependencies. Model cost estimation remains an optional host-supplied value; standalone use reports unknown cost unless an estimate is explicitly provided.


## Usage telemetry

`usage_metrics.py` records bounded numeric token/duration metadata in the LLM Runtime database. It never stores prompt or completion text. Callers can bind telemetry to a context-local task or supply an explicit external task ID. `list_usage_events()` accepts task IDs as correlation values and never joins or attaches the Task Runtime/Learning database.


## Cost estimation

`cost_estimation.py` validates explicit administrator-supplied model cost/energy profiles and estimates cost only when rates are configured. Unknown or invalid rates remain unknown; the module does not infer or invent provider pricing. Learning's model-selection adapter reuses this public estimator.
