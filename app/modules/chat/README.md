# Chat module

> **Release status:** `standalone = true`. Linux/Windows clean-copy install and tests, private conversation/audit stores, Host history/feedback/Research routes, Learning HTTP contract, and module-owned legacy Learning audit cutover have passed. Full-project acceptance remains deferred until all 17 modules are independent. The module owns its HTTP service, UI assets, private databases, and versioned optional Learning client. Legacy conversation rows use a read-only, checksummed, idempotent import; the Chat package now also owns the read-only, idempotent research-audit migration from the legacy Learning database. The Host schema registry only invokes Chat's public migration API before applying the module-owned retirement migration.

This package owns conversation history, response feedback, and privacy-preserving research audit persistence. It uses only the Python standard library and can run independently.

## Standalone installation

From a clean project, copy this folder and run `python -m pip install '.[http]'` inside it. The installed import package is `chat`. The standalone HTTP service is started with `portable-chat` (loopback-only by default; remote binding requires both `CHAT_ALLOW_REMOTE_BIND=1` and `CHAT_API_TOKEN`; every remote `/api/` request requires the configured bearer token). The source-tree import remains `app.modules.chat` for integration with this repository.

## Standalone use

Set `CHAT_MODULE_DB_PATH` and optionally `CHAT_MODULE_AUDIT_DB_PATH`, then import from `chat`. If omitted, databases are created under `~/.chat-module/`.

## Optional HTTP API

`routes.py` provides the versioned conversation CRUD, message append, feedback and UI endpoints as a module-owned FastAPI router. `api/app.py` exposes `create_app()` and the `portable-chat` command, so the module can serve its own UI and API without Host. Install the optional HTTP dependencies with `python -m pip install '.[http]'`; importing the core `chat` package does not require FastAPI. The Host may mount the same router without reimplementing Chat persistence or endpoint behavior.

## Host integration

The package is independently installable and owns both its conversation and audit databases. The repository's legacy adapters use those private databases by default. Chat has no in-process connection-factory or Task Runtime object ports. The Host Research compatibility adapter now delegates task execution through Research's public entrypoint and passes only primitive Task Runtime lease identity. Research owns checkpointing, model access, and Chat persistence through its versioned HTTP clients; no Chat application internals or Host callbacks are injected. Optional Learning candidate staging uses the immutable, versioned `CandidateStagingEvent` v1 data contract and Chat's own HTTP client; no callback sink is injected by Host. It is disabled by default in standalone installations; the Host explicitly enables it through `CHAT_LEARNING_API_ENABLED` and configures the versioned endpoint, timeout, and optional bearer token. An unavailable or disabled Learning service is a safe no-op. Chat never imports Learning. The conversation CRUD and feedback routes are owned by this package and mounted by the Host.

## Data ownership

The default conversation database now uses its own checksummed migration history. A pre-existing conversation schema is adopted only when its exact table/column/foreign-key shape and SQLite integrity checks match the known legacy schema; unknown schemas fail closed without modification. No Host connection factory is accepted; Chat always owns and migrates its private conversation database.


## Independent research audit persistence

`audit.py` stores privacy-preserving hashes, source provenance, bounded review metadata, and memory references in the Chat module's checksummed audit database. It never stores raw questions, answers, or source excerpts. Learning migration 51 transfers existing audit rows through separate SQLite connections and then removes the old Learning-owned table. Conversation/message persistence now uses the Chat-owned conversation database. Task ownership is validated by Research through the versioned Task Runtime HTTP contract before Chat persistence. Chat accepts no TaskContext object and never opens or attaches the Task Runtime database.


## UI ownership

The Host dashboard contains only a mount point for Chat history. The standalone service serves the same module-owned transcript UI at `/`. The package serves its transcript template, JavaScript and stylesheet through versioned HTTP endpoints. The browser client owns its fetch logic, styles, transcript rendering and feedback controls; it does not import Host dashboard helpers or access the Host Research form. The Research submission form remains a separate Host-integrated Research UI; Host composition connects it to Chat without placing Research logic inside the Chat package.

## Internal layout

- `domain/`: versioned integration-event contracts.
- `application/`: conversation history, response feedback and privacy-preserving audit services.
- `infrastructure/`: private SQLite database and storage adapters.
- `api/`: optional FastAPI transport; it depends only on Chat application services.
- Root-level modules remain compatibility facades for existing imports.


The Chat module exposes a versioned Research audit endpoint at `POST /api/chat/v1/research-audit`. It stores only privacy-preserving hashes and bounded source/review metadata through the Chat-owned audit repository. The optional Learning candidate endpoint is `POST /api/learning/v1/chat-candidates` with contract version 1.
