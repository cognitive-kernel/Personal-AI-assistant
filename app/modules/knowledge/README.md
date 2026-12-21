# Knowledge module

<badge color="success">`standalone = true`</badge>

The module has passed isolated Linux/Windows installation, Host consumer and migration integration, and the Knowledge-owned legacy factual-data cutover. The Host schema registry performs only the one-time compatibility migration; Knowledge runtime does not open or depend on the Learning database.

Portable, independently installable Knowledge domain package. The package owns factual-claim policy and persistence, evidence and test records, immutable claim revisions, review/lifecycle audit history, source freshness history, source-attributed HTML indexing, semantic-review contracts, and the private SQLite schema. It does not import Host, Learning, Research, Storage, or another application module.

## Install

Copy this directory into another project and run:

```sh
python -m pip install .
```

Import the public package as `knowledge`. The core package has no mandatory third-party runtime dependencies; FastAPI/Pydantic and the HTTP test client are isolated in the optional `http` extra.

## Public APIs

- `knowledge.factual_knowledge`: create/search claims, attach evidence and tests, enforce lifecycle/evidence transitions, read immutable revisions and review history, and perform the copy-only legacy factual transfer.
- `knowledge.repository.connection()`: open a transaction against the module-owned database and initialize checksummed migrations.
- `knowledge.source_checks`: maintain bounded source-revalidation history through injected claim lookup, lifecycle-transition, URL-validation, and document-fetch ports.
- `knowledge.services.verification`: execute the factual-claim verification workflow through injected Host ports for sandbox execution, consent, live-source fetching, and Task Runtime lease fencing.
- `knowledge.source_index`: index and retrieve source-attributed HTML chunks using the module-owned FTS5 index and DNS-pinned HTTPS transport.
- `knowledge.semantic_review`: deterministic factual-review rubric, documentation-version matching, strict response validation, and fail-closed adjudication. Model inference and settings are injected callables.
- `knowledge.evaluate_claim_test_coverage`, `knowledge.recall_at_k`, `knowledge.precision_at_k`, and `knowledge.reciprocal_rank`: deterministic policy and retrieval metrics.

## HTTP API

`knowledge.api.source_routes.create_source_router` provides the source-index endpoints using injected ingest/list/search and authentication ports. It does not import Host or another module. FastAPI and Pydantic are optional; install the HTTP API extra with `python -m pip install '.[http]'`. Install the test dependencies with `python -m pip install '.[test]'`. Factual verification routes are also module-owned and receive task, sandbox, settings and authentication through explicit Host ports. Temporary-candidate lifecycle routes belong to the separate Learning module.

## Private database

The database path is controlled by `KNOWLEDGE_DB_PATH` (default: `~/.knowledge/knowledge.sqlite3`). Knowledge owns its connection lifecycle, transactions, checksummed migration history, fail-closed handling of unknown schema objects, exact schema-drift checks, and integrity/foreign-key validation. Existing databases are backed up and verified before a pending schema upgrade.

Schema version 3 owns ten factual-domain tables: claims, evidence, tests, relations, review cache, immutable revisions, lifecycle review events, manual reviews, source checks, and oracle reviews. Source-index and source-freshness tables are also Knowledge-owned.

## Legacy data transfer and rollback

Learning migration 49 copies the source-index rows/chunks into Knowledge through separate connections, verifies the transfer, and removes the old Learning-owned source-index tables. Learning migration 57 similarly transfers the former factual source-revalidation history before dropping that legacy table.

The factual claim/evidence/test/revision domain is copied from Learning into Knowledge at Learning database initialization. The transfer:
- uses separate read-only source and private target connections (never `ATTACH`);
- preserves primary keys, timestamps, cache keys, and revision history;
- validates source/target columns, every copied row, row counts, and foreign keys;
- is idempotent and rolls back on identifier conflicts;
- never modifies or deletes the legacy factual rows.

Knowledge's factual-verification and source-index routes, Host verification workers, source-freshness handlers, Chat retrieval, and the Learning claim writer now use the Knowledge repository. Learning evidence is committed in Learning first; factual claims are then written through the versioned Knowledge HTTP API. For task-originated writes, Learning forwards task ID, worker identity, lease epoch, expected task type, and expected payload. Knowledge validates that lease through its Task Runtime client and holds its private SQLite write transaction open through the final ownership check; lease loss rolls back the Knowledge transaction. Learning no longer uses a Learning-database transaction as a proxy guard for a separate Knowledge commit.

The Host schema registry coordinates the one-time legacy transfer only: it exports factual data from the old Learning schema, Knowledge validates/imports it, and migration version 60 retires the legacy factual tables only after the row-count-validated transfer succeeds. A verified pre-migration backup is retained for rollback. Failed imports leave the legacy tables intact for retry. This is a compatibility migration, not a runtime dependency; the Knowledge package does not import Host, Learning, Research, or Storage.

## Host integration ports

The application Host composes Knowledge with task registration, model configuration/inference, and Task Runtime. The source-index and factual-verification route factories are module-owned; temporary candidate lifecycle routes belong to Learning. Knowledge itself never imports those Host implementations or opens another module's database.

## Acceptance and tests

Run the deterministic acceptance benchmark:

```sh
python scripts/run_acceptance_eval.py
```

Run the package tests:

```sh
python -m pytest tests
```

The packaging test installs the package outside the Host, initializes the private database, and verifies the module's public APIs. Transfer tests cover idempotency, exact row preservation, foreign-key validation, fail-closed behavior, and rollback on conflicts.


## Internal layout

- `domain/`: factual claims, semantic review, claim/test coverage and retrieval metrics.
- `application/`: source freshness checks and source indexing workflows.
- `adapters/`: DNS-pinned HTTP transport.
- `infrastructure/`: private database, schema and repository.
- `api/`: injected factual-verification and source-index routes.
- `scripts/` and `benchmarks/`: module-owned evaluation tooling and fixtures.
- Root-level modules remain compatibility facades.
