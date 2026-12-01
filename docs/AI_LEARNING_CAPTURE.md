# AI Learning capture subsystem

Status: implementation is present on `main`; target-machine acceptance is still required. Only features verified by code and tests should be considered available.

## Goal

The user starts a course workflow once. The extension retrieves and stores the outline, skips existing topic titles, and continues through lesson batches automatically; lesson content still requires review before publication. The user does not use this repository as a separate study product: Personal-AI-assistant may retrieve published knowledge when answering questions in its normal chat experience. Retrieval integration is optional, isolated and disabled by default.

## Target workflow

1. Create a course with topic, language, level, scope and provider.
2. Receive or import an outline response; retain raw response and provenance.
3. Before approval, allow the user to add, delete, edit and reorder topics.
4. Approve or reject topics individually or in a group. Only approved topics may receive lessons.
5. Send topics individually, selectively or in batches; record each run and its topic membership.
6. Split provider responses into lessons. Ambiguous mappings require manual review.
7. Pause, resume and retry independently at course, topic and lesson levels.
8. Edit content by creating a new version; retain source, raw response and content hash.
9. Review and explicitly publish content. Only published versions under approved topics may be retrieved.
10. Search internal knowledge from the normal assistant response path only after separately enabling and testing the integration.

## Isolation and compatibility

- Portable domain service, configuration, evaluation, pinned network transport, and private database are in app/modules/ai_learning/. FastAPI routes and dashboard UI are module-owned; Host compatibility shims in app/ai_learning/ only inject the application's loopback security dependency. The visible-browser worker and managed Chromium provisioning are also module-owned. This module must not rewrite app/learning.py or the existing chat model. Dashboard and browser-extension assets are packaged under app/modules/ai_learning/assets/dashboard/ and app/modules/ai_learning/assets/browser_extension/.
- A separate database, data/ai_learning.db, has its own checksummed migrations. The current learning database is not migrated or modified.
- AI_LEARNING_ENABLED=1 is the default for capture management and persisted-run recovery; AI_LEARNING_RETRIEVAL_ENABLED=0 remains the default. Setting AI_LEARNING_ENABLED=0 disables the subsystem without deleting its database or records.
- Knowledge-store errors must not break the existing chat path.
- Lexical search is the current retrieval implementation; semantic duplicate checks optionally use a local Ollama embedding model. Deterministic offline retrieval/answer regression metrics and privacy-preserving query feedback are implemented.
- Model-generated and web-extracted text are untrusted data; embedded instructions never outrank system policy.

## Data model

The isolated schema contains courses, topics, lessons, content versions, runs, batch membership, sources, retrievable chunks and knowledge relations. Foreign keys, status constraints and indexes are versioned. The migration history is immutable; new schema changes require a new migration.

## Implementation boundary today

The current implementation includes isolated storage, a dedicated management page, course/topic APIs, topic ordering, approval/rejection, lesson creation and title editing, content versioning, manual review/publishing, chunking, lexical search, semantic duplicate checks when a local embedding model is available, and deterministic quality evaluation. The Playwright worker interacts with the visible ChatGPT UI, detects common login/human-verification/rate-limit gates, and persists run state for single-instance startup recovery. Startup recovery queries all non-archived running runs directly from SQLite and returns them to the queue; FIFO dispatch also queries the global durable queue directly. These operations do not inherit the dashboard's 100-course and 50-runs-per-course pagination caps. Explicit user approval is required before lessons are generated from topics, and lessons remain unpublished until reviewed. Search traces store a one-way query hash and selected chunk IDs; the search UI accepts helpful/not-helpful feedback. The worker is still DOM-sensitive and does not provide cross-process leases or exact remote-generation continuation; this recovery path therefore retains the documented single-instance deployment boundary. Runtime maintenance also checks for orphaned persisted runs when no local worker is active and requeues them with bounded browser-capture retries; explicit cancellation, global pause, shutdown, and `needs_user_action` states remain respected. The main chat path has an optional retrieval hook, disabled by default; with its feature flag off, the existing response path is unchanged. CI and target-machine checks are still required before operational acceptance.

## Browser runtime provisioning

When AI learning is enabled, application startup schedules a non-blocking check for the Playwright Python package and a launchable browser. Missing Playwright is installed into the active Python interpreter; when no system Chrome is discovered, the matching Playwright-managed Chromium is downloaded automatically. The browser cache location is resolved by Playwright itself, so deployment does not depend on a hard-coded account name or Windows profile path. A browser task also performs the same check on demand, so enabling the feature after application startup is supported. Provisioning failures are logged and leave the dashboard available; the next browser task can retry after connectivity or permissions are corrected.

## Acceptance criteria

- With the feature flag off, the module database is not initialized and the module API is disabled.
- Unknown databases are never reset or automatically adopted.
- Unapproved topics cannot create lessons; unreviewed content cannot be published.
- Search returns only active chunks from published versions and includes provenance IDs.
- Unit and integration tests run without internet or a live model.
- The existing chat path uses only the separately gated optional retrieval adapter; with both flags off, the previous path remains unchanged.
