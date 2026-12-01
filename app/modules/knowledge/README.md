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


## Private database foundation

This module owns its SQLite database path through `KNOWLEDGE_DB_PATH` (default: `~/.knowledge/knowledge.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.

## Independent source index

The source-attributed HTML index is implemented in `source_index.py` and uses this module's `KNOWLEDGE_DB_PATH` SQLite database. Its schema, FTS5 index, migrations, chunking, search, and source metadata are owned by Knowledge. The module carries its own DNS-pinned HTTPS transport in `pinned_http.py`; it does not import Research, Host, or Learning internals.

The former Learning database tables are removed by Learning migration 49. During upgrade, source rows and chunks are copied through separate SQLite connections into the Knowledge database, validated, and only then removed from Learning. No cross-database `ATTACH` or shared connection is used.

## Factual source freshness history

`source_checks.py` owns bounded revalidation history in the same private Knowledge database. It receives claim lookup, lifecycle transition, URL validation, and document-fetch operations as injected ports; it does not import Learning, Research, or Host code. Only up to three saved official/source-code URLs are checked per request. A changed, missing, blocked, or unavailable source can request a lifecycle transition to `needs_review`; the module never upgrades evidence levels or claims truth.

Learning migration 57 copies the former `factual_source_revalidation_history` rows into Knowledge using separate read-only/source and destination connections, validates the transferred row count, then drops the old Learning-owned table. The claim/evidence records themselves remain in Learning for a later, separately tested migration.


## Independent semantic review contract

`semantic_review.py` owns the deterministic factual-review rubric, documentation-version matching, strict response validation, and final fail-closed adjudication. Settings lookup, model identity, and model inference are injected callables. The portable package does not import Ollama, the Host configuration layer, or another module. A model review remains advisory evidence: it is not proof of truth, and unattested model weights cannot approve a claim.


## Factual claim policy extraction

The deterministic factual-claim domain policy now lives in `factual_knowledge.py` and is exported as `knowledge.factual_knowledge`. The former `app.factual_knowledge` import path is a compatibility alias only. This extraction moves policy ownership, not persistence: the factual claim/evidence/test/revision tables and their repository connections are still owned by the legacy Learning database. The module does not claim database-backed factual-knowledge independence until its own schema, repositories, data migration, and host cutover are completed.
