# Quality primitives module

This is the standalone, standard-library-only evaluation slice of Quality. It contains strict versioned bilingual dataset validation and transparent lexical diagnostics. It does **not** claim that the full Quality domain is migrated: live model evaluation, Ollama integration, database/audit persistence, assessment review, routes, UI, runner scripts and their dependencies remain outside this package for a later phase.

## Install and use

Copy this directory to another project and run `python -m pip install .`. Import from `answer_quality`.

## APIs

- `load_cases` validates the packaged JSONL benchmark.
- `evaluate_answer_surface` and `summarize_surface_results` return lexical diagnostics only, not a semantic quality score.

## Tests

Run `python -m pytest tests`. No host application, database, model server or other module is required.
