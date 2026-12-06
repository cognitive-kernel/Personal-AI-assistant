# Experience module

A portable package for versioned Experience records, hypothesis proposals, hybrid lexical/vector retrieval, explicit feedback, source revalidation history, consent, and a private SQLite database. LLM, retained-knowledge, embedding, source-fetch, sandbox, consent, and task-ownership dependencies are injected; the package does not import Host or another module.

## Install

Copy this directory into another project and run `python -m pip install .`; install `python -m pip install .[web]` when using the optional FastAPI routes. Import from `experience`.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `EXPERIENCE_DB_PATH` (default: `~/.experience/experience.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module-owned database stores auto-capture consent and audit events, explicit feedback, bounded source-check history, versioned Experience records, and a rebuildable embedding cache. These repositories share one monotonic checksummed migration stream in `experience_schema_migrations`; the module database adapter rejects untracked schemas and adopts recognized earlier feature-local migration histories without rewriting them.


## Independent auto-capture consent

`consent.py` owns opt-in research-chat capture consent and append-only grant/revoke audit events in the `EXPERIENCE_DB_PATH` database. It fails closed when the private store is unavailable. Consent state is module-owned. Legacy Settings consent is transferred only through the versioned `experience-consent-export` JSON contract; the package never opens the Settings database.


## Independent source revalidation history

`source_checks.py` owns source-check fingerprints and outcomes in the Experience database. It has no imports from the host, Research, or another module; parent-record lookup, URL policy enforcement, and HTTPS document retrieval are injected by the embedding application. The database stores only a content fingerprint and bounded metadata, not full page contents. A changed source never marks an experience as verified.


## Independent retrieval feedback

`feedback.py` owns explicit positive/negative retrieval feedback in the Experience database. It stores the experience ID as an external identifier without a cross-database foreign key. The host injects a status lookup before writes/deletes; the package itself has no dependency on the host or the experience-record repository.


## Independent vector cache

`embedding_cache.py` owns the bounded, versioned vector cache. Cache keys use external experience IDs, versions, and model identifiers without foreign keys into Learning. The cache is rebuildable and capped at 5,000 vectors by default. The Host/legacy owner exports cache rows to the versioned `experience-embedding-export` JSON contract; Experience imports only that file and never opens or queries the Learning database. The module exposes validated get/save/metrics functions and contains no Ollama or Host dependency.


## Module-owned UI

The Experience UI markup and JavaScript live under assets/ui and are served by the module routes. The main Host page contains only a mount point and script reference; the module UI uses textContent and DOMParser rather than HTML injection.

## HTTP routes

`routes.py` owns the Experience API contracts and endpoints. The Host injects its task queue and sandbox-consent provider and adds its loopback-only security dependency; the module has no Host imports.

## Controlled test task

`task_handlers.py` owns bounded Python harness validation, official-source excerpt verification, and the controlled experience-test task handler. Task Runtime, sandbox execution, consent, source fetching, and Experience service ports are injected through `configure_task_runtime`.

## Service API

`service.py` owns hypothesis proposal validation, retained-knowledge-to-experience orchestration, record lifecycle, version history, rollback, and retrieval entry points. The Host injects the LLM provider and task-mutation guard through `configure_runtime`. Retained legacy knowledge lookup is supplied by the Learning-owned `retained_knowledge` reader; Host injects the retained-knowledge lookup. Experience does not use Learning SQL; records and snapshots are imported through the versioned `experience-records-export` JSON contract.

## Hybrid retrieval

`retrieval.py` owns bounded hybrid lexical/vector ranking, feedback-aware reranking, embedding-cache metrics, and concurrent cache-fill coordination. Settings and the embedding provider are injected through `configure_runtime`; without an embedding provider the module falls back to lexical retrieval.

## Independent Experience records

`records.py` owns Experience records, immutable version snapshots, evolution reports, rollback, and warning retrieval. The records and snapshots live in the Experience database; Knowledge and consensus IDs are external references without cross-database foreign keys. For asynchronous controlled mutations, the host injects a task-ownership context manager. It holds the Task Runtime transaction lock across the Experience transaction and revalidates the owner/epoch/expiry before commit; the package does not import Task Runtime or Host code.


## Internal layout

- `domain/`: source URL identity and normalization contracts.
- `application/`: consent, feedback, records, retrieval, source checks and task orchestration.
- `infrastructure/`: the private SQLite database and schema migrations.
- `api/`: optional HTTP routes and their UI asset serving.
- `assets/`: module-owned browser UI assets.
- Root-level Python modules remain compatibility facades.


The module exposes a versioned external API at /api/experience/v1 for experience search, failure search, list/get/create/update and auto-capture consent. All v1 routes require X-Contract-Version: 1 and optionally enforce EXPERIENCE_API_TOKEN.
