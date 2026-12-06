# Learning module

A portable Learning package containing its built-in curriculum catalog and deterministic curriculum expansion, deterministic rubric scoring, Persian/Arabic normalization, advisory semantic assessment review, retained-knowledge access contracts, and module-owned persistence.

## Package layout

- `domain/`: deterministic rubric/scoring rules, fail-closed evidence gate, versioned prompt registry, curated Oracle catalog and human-adjudicated Oracle evaluation, cost estimation, per-job generation budgets, quality diagnostics, adaptive difficulty guidance, cycle-safe prerequisite graph policy, and spaced-repetition policy.
- `application/`: semantic assessment-review use case and provenance-preserving chat-candidate staging, both backed by the module-owned database.
- `infrastructure/`: private database lifecycle, checksummed schema migrations, retained-knowledge persistence, and an idempotent legacy chat-candidate data importer.
- `api/`: versioned HTTP endpoints for chat-candidate staging staged-candidate review/review-history/sandbox-review APIs, durable learning-job task lifecycle/escalation policy, and candidate web/peer/sandbox review orchestration. Candidate routes are created through explicit database, authentication and policy ports; the module contains the API validation and lifecycle orchestration.
- `fixtures/`: versioned rubric calibration data.
- `tests/`: tests owned exclusively by this module.

The former root imports remain compatibility aliases. Implementations are kept in the responsibility-specific packages.

## Install

Run `python -m pip install .` from this directory. Import the package as `learning_module`.

## Current migration boundary

The module owns its SQLite database path through `LEARNING_MODULE_DB_PATH` (default: `~/.learning/learning.sqlite3`). Its database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, fail-closed schema validation, and verified backup-before-upgrade behavior. It does not import the Storage module or Host database code.

The rubric scorer, curated Oracle policy/evaluation, semantic-review store, and unverified chat-candidate store are module-owned. The candidate importer copies records from the legacy Learning database into the private store, verifies every source row by ID and content fingerprint, and never deletes or modifies the source database. The remaining four module-owned legacy files are `app/browser_learning.py`, `app/curriculum_evolution.py`, `app/learning_candidate_channels.py`, and `app/learning_knowledge_graph.py`. The chat-candidate implementation has moved into this package and its legacy root implementation has been removed. Their browser-worker, curriculum, candidate-ledger, and knowledge-graph persistence still uses the legacy Learning database and must be moved behind module-owned repositories and versioned API/CLI contracts. Chat candidate staging, Programming context retrieval and Task Runtime task lookup/dispatch cross module boundaries only through versioned HTTP contracts. Chat and Programming each own their outbound client, bounded timeout, optional bearer token, credential filtering, and no-op/empty-context fallback. Programming accepts only hash-verified records explicitly marked unverified and treats them as untrusted prompt data. The Host mounts the versioned router and runs the module-owned idempotent data migration from the old Learning database. The source database is never modified or deleted. The Learning browser assets (`learning.js` and `learning-candidates.js`) are module-owned under `assets/ui/`; the Host dashboard shell only mounts them from the Learning menu/section. Each asset owns its DOM lookup and same-origin HTTP client and does not import or consume Host dashboard JavaScript. Their task-list and task-event reads use only the `/api/learning/tasks` namespace; a Host-owned read-only adapter bridges those requests to Task Runtime, so the browser UI does not call `/api/tasks` or depend on another module's API namespace. The retained-knowledge reader still receives the legacy Learning connection provider from Host; the table remains in the legacy Learning database until persistence cutover.

## Semantic review integration

The assessment-review API accepts injected settings, model transport, and saved-attempt lookup ports through `learning_module.assessment_review.configure_runtime`. Its results are advisory and never alter deterministic scores. Review records are stored in the module-owned database.

## Tests

Run `python -m pytest tests`.


## Validation

The module's package tests run in an isolated environment with only Learning dependencies. A separate Host-composition smoke test verifies the lazy port wiring without running the project-wide test suite.


## انتقال منطق پیشنهادهای تطبیق مسیر به Learning

سرویس تولید/بازبینی پیشنهادهای تقویت سرفصل و بازبینی منبع به `application/curriculum_evolution.py` منتقل شده است. این سرویس فقط پیشنهاد می‌سازد؛ تغییر مسیر یا صف‌گذاری بازتولید درس فقط پس از تصمیم صریح کاربر انجام می‌شود. منطق اصلی دیگر در Host نیست و فایل Host صرفاً پورت‌های DB و source-sync را در زمان composition متصل و API قدیمی را بازصادر می‌کند.

**محدودیت فعلی استقلال:** سرویس هنوز برای DB و task-dispatch از پورت‌های تزریق‌شده در Host استفاده می‌کند. این استخراج، انتقال مالکیت منطق است نه اعلام استقلال کامل؛ تا جایگزینی این دو اتصال با قراردادهای مستقل و اجرای تست بستهٔ تمیز، `standalone=false` باقی می‌ماند.


## Recommendation service ownership

The deterministic, non-autonomous recommendation policy now lives in `application/recommendations.py`. Semantic review evidence is read through the Learning-owned assessment-review service. The Host adapter only injects the current database port and re-exports the API.

This is not yet a standalone database boundary: the path/topic/job tables are still supplied through the Host DB port. Keep `standalone=false` until those records are owned by Learning and the DB port is replaced with an approved external contract.


## Browser learning worker ownership

The browser-learning course lifecycle, retry policy, lease heartbeat, recovery, and CDP interaction now live in `application/browser_learning.py`. The Host adapter only configures the current database port and exposes the module implementation for existing application entry points.

The worker still persists its course/lesson/lease tables through the Host DB port. This is an ownership extraction, not a standalone-storage claim; the database transport and schema ownership must still be replaced before enabling standalone mode.


## Spaced-repetition service ownership

The persistence service for review events and due schedules now lives in `application/spaced_repetition.py`; the deterministic scheduling policy remains in `domain/spaced_repetition.py`. The Host adapter only configures the database port and exposes the module API. The current review/path tables are still in the legacy Host database, so this is not a standalone-storage claim.


## Durable budget service ownership

Per-job and global daily request/token reservations now live in `application/durable_budget.py`. Host only supplies the current DB port. The service still accepts the worker lease context structurally for stale-task fencing; an independently verifiable Task Runtime lease contract and Learning-owned budget tables are still required before standalone mode.


## Candidate-channel ledger ownership

The idempotent channel reservation, attempt-generation fencing, immutable completion, and bounded result validation now live in `application/candidate_channels.py`. The Host adapter only configures the legacy database port. Worker lease context remains a structural input for stale-worker fencing; the database and lease contract are not yet standalone.


Temporary candidate review evidence, readiness checks, model/source validation and promotion policy live in `application/candidate_lifecycle.py`. The current Host composition still supplies legacy database and reviewer/provider adapters; this is a migration bridge, not standalone approval.
