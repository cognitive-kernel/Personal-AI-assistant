# Knowledge primitives module

This is the first independently distributable slice of Knowledge. It contains deterministic, standard-library-only policy/evaluation primitives and their versioned acceptance dataset. It does **not** claim that the full Knowledge domain (database-backed claims, source verification, routes, tasks, retrieval orchestration, UI) has been migrated.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `knowledge`.

## APIs

- `extract_candidate_claims`, `evaluate_claim_test_coverage`
- `recall_at_k`, `precision_at_k`, `reciprocal_rank`, `evaluate_ranked_queries`

## Acceptance benchmark

Run `python scripts/run_acceptance_eval.py`. The benchmark is deterministic and evaluates structural mapping policy only; it does not establish semantic adequacy of tests or truth of claims.

## Tests

Run `python -m pytest tests`. No host application, database, model server, or other module is required.
