# Learning module

A portable Learning package containing its built-in curriculum catalog and deterministic curriculum expansion, deterministic rubric scoring, Persian/Arabic normalization, advisory semantic assessment review, retained-knowledge access contracts, and module-owned persistence.

## Package layout

- `domain/`: deterministic rubric/scoring rules, fail-closed evidence gate, versioned prompt registry, curated Oracle catalog and human-adjudicated Oracle evaluation, cost estimation, per-job generation budgets, quality diagnostics, adaptive difficulty guidance, cycle-safe prerequisite graph policy, and spaced-repetition policy.
- `application/`: semantic assessment-review use case and provenance-preserving chat-candidate staging, both backed by the module-owned database.
- `infrastructure/`: private database lifecycle, checksummed schema migrations, retained-knowledge persistence, and an idempotent legacy chat-candidate data importer.
- `api/`: versioned HTTP endpoints for chat-candidate staging, candidate review/history/sandbox review, learning-job lifecycle and escalation, and web/peer/sandbox review orchestration. Default routers use Learning-owned persistence, validation and authentication; optional test seams do not require Host-owned services.
- `fixtures/`: versioned rubric calibration data.
- `tests/`: tests owned exclusively by this module.

The former root imports remain compatibility aliases. Implementations are kept in the responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the package as `learning_module`.

## Current migration boundary

The module owns its SQLite database path through `LEARNING_MODULE_DB_PATH` (default: `~/.learning/learning.sqlite3`). Its database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed schema validation, and verified backup-before-upgrade behavior. It does not import the Storage module or Host database code.

The rubric scorer, curated Oracle policy/evaluation, semantic-review store, browser-course lifecycle, curriculum-evolution service, candidate-channel ledger, knowledge graph, recommendation policy, spaced-repetition service, and unverified chat-candidate store are owned by this package. The former root-level Learning files are compatibility facades only; their implementations and persistence adapters live under `application/`, `domain/`, and `infrastructure/`. Learning owns its SQLite path, connection lifecycle, schema migrations, and repositories. Its legacy importer is idempotent and verifies source rows by ID and content fingerprint; it does not delete or modify the source database. Chat candidate staging, Programming context retrieval, Research source acquisition, Sandbox execution/consent, Experience evidence, Knowledge retrieval/review, Ollama inference, and Task Runtime task dispatch/control use Learning-owned clients and versioned HTTP contracts. Each client owns bounded timeouts, optional bearer tokens, response validation, and an explicit degraded fallback. Programming receives only hash-verified records explicitly marked unverified and treats them as untrusted prompt data. The Host only mounts the public router, browser assets, and module entrypoints; it no longer injects Learning database connections, repositories, Task Runtime managers, or in-process HTTP transports. The Learning browser assets (`learning.js` and `learning-candidates.js`) are module-owned under `assets/ui/`; the Host dashboard shell only mounts them from the Learning menu/section. Each asset owns its DOM lookup and same-origin HTTP client and does not import or consume Host dashboard JavaScript. Task-list and task-event reads remain behind Learning's public API namespace; Learning then uses its own Task Runtime client rather than an in-process Host bridge.

## Semantic review integration

The assessment-review API owns its validation and persistence policy. Optional model/reviewer integrations are invoked through Learning-owned external clients and fail closed to an advisory unavailable result. Results never alter deterministic scores; review records are stored in the module-owned database.

## Tests

Run `python -m pytest tests`.


## Validation

The module's package tests run in an isolated environment with only Learning dependencies. A separate Host-composition smoke test verifies that Host imports only public Learning entrypoints and does not inject in-process database or service ports. The repository-wide test suite is intentionally skipped until every module passes its independent acceptance gates.


## انتقال منطق پیشنهادهای تطبیق مسیر به Learning

سرویس تولید/بازبینی پیشنهادهای تقویت سرفصل و بازبینی منبع در `application/curriculum_evolution.py` قرار دارد. این سرویس فقط پیشنهاد می‌سازد؛ تغییر مسیر یا صف‌گذاری بازتولید درس فقط پس از تصمیم صریح کاربر انجام می‌شود. DB و task-dispatch از زیرساخت و کلاینت‌های متعلق به Learning استفاده می‌کنند و Host فقط API عمومی را mount می‌کند.


## Recommendation service ownership

The deterministic, non-autonomous recommendation policy lives in `application/recommendations.py`. Semantic review evidence and path/topic/job records are read through Learning-owned services and its private database. The Host adapter is a compatibility alias only. `standalone=false` remains until all optional-service and clean-copy acceptance tests pass.


## Browser learning worker ownership

The browser-learning course lifecycle, retry policy, lease heartbeat, recovery, and CDP interaction live in `application/browser_learning.py`. Course, lesson, and worker-lease records use Learning's private database. The Host adapter is a compatibility alias only; it does not configure a database connection.


## Spaced-repetition service ownership

The persistence service for review events and due schedules lives in `application/spaced_repetition.py`; the deterministic scheduling policy remains in `domain/spaced_repetition.py`. Both use Learning's private database. The Host adapter is a compatibility alias only.


## Durable budget service ownership

Per-job and global daily request/token reservations live in `application/durable_budget.py` and use Learning's private database. Worker lease identity is validated through the Task Runtime HTTP contract for task-bound operations; no Host database connection is injected.


## Candidate-channel ledger ownership

The idempotent channel reservation, attempt-generation fencing, immutable completion, and bounded result validation live in `application/candidate_channels.py` and use Learning's private database. Task lease checks cross the Task Runtime HTTP boundary; the Host adapter is a compatibility alias only.


Temporary candidate review evidence, readiness checks, model/source validation and promotion policy live in `application/candidate_lifecycle.py`. Persistence is Learning-owned; optional reviewer, model, source, sandbox and task services are accessed through module-owned external clients. `standalone=false` remains until every optional dependency's enabled/disabled behavior and clean-copy execution are verified.


## Module-owned maintenance lifecycle

Periodic reconciliation of durable Learning tasks, curriculum release monitoring,
and browser-course recovery/dispatch are owned by
`application/lifecycle.py`. The public package API exposes
`start_maintenance()`, `stop_maintenance()`, and `maintenance_running()`.
The default interval is 60 seconds; the first periodic pass runs after one
interval because Host startup already performs one-time recovery before the
HTTP server accepts requests. Each maintenance concern is isolated so one
failure does not prevent the others from running on the next cycle.

Host composition starts and stops this lifecycle through the Learning public
API. Factual-knowledge maintenance and AI Learning orphan recovery are still
Host-scheduled and are tracked as separate ownership work. The module remains
`standalone = false` until the remaining Host callbacks and all independent
acceptance gates are completed.
