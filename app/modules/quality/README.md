# Quality primitives module

This package owns strict versioned bilingual dataset validation, transparent lexical diagnostics, deterministic lesson-structure diagnostics, and redacted benchmark run history. Host-specific Ollama and Chat-audit integrations are injected by the application CLI. This is a portable library/benchmark module and intentionally has no web UI or application-specific HTTP routes.

## Install and use

Copy this directory to another project and run `python -m pip install .`. Import from `answer_quality`.

## APIs

- `load_cases` validates the packaged JSONL benchmark.
- `evaluate_answer_surface` and `summarize_surface_results` return lexical diagnostics only, not a semantic quality score.
- `run_evaluation` executes a benchmark using injected answer-generation, audit-lookup and model-inventory callables; it has no Host or database imports.
- `evaluate_learning_value` provides a deterministic bilingual lesson-structure heuristic. Its score is advisory only and is never factual verification or an automatic retention decision.

## Tests

Run `python -m pytest tests`. No host application or model server is required; database tests use a temporary private SQLite path.


## Private database foundation

This module owns its SQLite database path through `QUALITY_DB_PATH` (default: `~/.quality/quality.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module owns a checksummed `quality_runs` history table. `repository.save_report()` stores run metadata and a redacted report (assistant answer and prompt text are omitted); `get_report()` and `list_reports()` provide bounded retrieval. The Host CLI injects `save_report` into the portable runner, so the benchmark can still run without persistence when no store port is supplied.


## Portable benchmark runner

`runner.py` executes the benchmark without importing the application Host, Chat, database, or model client. It receives answer generation, privacy-preserving audit lookup, and model inventory as callables; dataset metadata and runtime provenance are explicit values. The application script is a thin adapter that injects those ports.


## Internal layout

- `domain/`: benchmark dataset validation and deterministic answer/learning diagnostics.
- `application/`: benchmark execution with injected inference and audit ports.
- `infrastructure/`: private database, schema and redacted run-history repository.
- `benchmarks/`: versioned packaged JSONL fixtures.
- Root-level modules remain compatibility facades.
