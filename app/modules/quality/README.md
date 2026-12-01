# Quality primitives module

This is the standalone, standard-library-only evaluation slice of Quality. It contains strict versioned bilingual dataset validation and transparent lexical diagnostics. It does **not** claim that the full Quality domain is migrated: Ollama integration, database/audit persistence, assessment review, routes, UI and their dependencies remain outside this package for a later phase.

## Install and use

Copy this directory to another project and run `python -m pip install .`. Import from `answer_quality`.

## APIs

- `load_cases` validates the packaged JSONL benchmark.
- `evaluate_answer_surface` and `summarize_surface_results` return lexical diagnostics only, not a semantic quality score.
- `run_evaluation` executes a benchmark using injected answer-generation, audit-lookup and model-inventory callables; it has no Host or database imports.
- `evaluate_learning_value` provides a deterministic bilingual lesson-structure heuristic. Its score is advisory only and is never factual verification or an automatic retention decision.

## Tests

Run `python -m pytest tests`. No host application, database, model server or other module is required.


## Private database foundation

This module owns its SQLite database path through `QUALITY_DB_PATH` (default: `~/.quality/quality.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module owns a checksummed `quality_runs` history table. `repository.save_report()` stores run metadata and a redacted report (assistant answer and prompt text are omitted); `get_report()` and `list_reports()` provide bounded retrieval. The Host CLI injects `save_report` into the portable runner, so the benchmark can still run without persistence when no store port is supplied.


## Portable benchmark runner

`runner.py` executes the benchmark without importing the application Host, Chat, database, or model client. It receives answer generation, privacy-preserving audit lookup, and model inventory as callables; dataset metadata and runtime provenance are explicit values. The application script is a thin adapter that injects those ports.
