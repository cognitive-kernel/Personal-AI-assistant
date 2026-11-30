# LLM Runtime primitives module

This package contains the independent, standard-library-only model metadata and hardware-aware context-window selection component, including its JSON CLI bridge.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`.

## Scope

This is not the complete LLM Runtime module. Ollama HTTP/API clients, model lifecycle, pinned HTTP transport, configuration, hardware discovery, process control, routes, and UI remain for subsequent migration phases. The context selector itself has no Host or sibling-module imports.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LLM_RUNTIME_DB_PATH` (default: `~/.llm-runtime/llm_runtime.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
