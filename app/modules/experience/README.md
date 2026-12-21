# Experience module

The Experience package owns versioned records, source evidence, retrieval, feedback, private persistence, and its controlled-test lifecycle. It imports no Host or sibling-module implementation. Optional peers are accessed only through module-owned HTTP or subprocess adapters.

## Install and run

Copy this directory into an empty project and run `python -m pip install .`. The core has no mandatory third-party runtime dependencies. Install `python -m pip install '.[http]'` for HTTP routes, `python -m pip install '.[server]'` for the standalone ASGI server, or `python -m pip install '.[test]'` for tests. Start the standalone loopback API with `experience-api` (default port 8016) or construct it with `experience.api.create_app()`. Import public functionality from `experience`.

## Public APIs

- `experience.service`: hypothesis proposals, record lifecycle, version history and rollback.
- `experience.retrieval`: hybrid lexical/vector retrieval with rebuildable, module-owned cache.
- `experience.source_checks`: source revalidation history and versioned export/import.
- `experience.task_handlers`: controlled-test validation and worker HTTP entrypoint.
- `experience.api`: standalone HTTP app and versioned API.
- `experience.infrastructure.http_clients`: typed clients for Task Runtime, Research and LLM Runtime.

## External module contracts

Task Runtime, Research, LLM Runtime and Learning are accessed with HTTP contract version 1. Each independent client owns URL validation, bearer-token handling, timeout, response-size checks, version validation, and typed unavailable errors. Peer services can be independently disabled with the manifest environment flags. When unavailable, Experience keeps its local record and lexical retrieval functionality available; evidence-dependent verification, lease-protected writes and LLM generation fail closed.

Sandbox consent is queried over `GET /api/sandbox/consent` using contract v1. The module does not import Sandbox code. Controlled harnesses execute in a module-owned Docker subprocess with a digest-pinned official Python image, no network, a read-only workspace, dropped capabilities, no-new-privileges, and bounded time/output/resources. Sandbox execution is disabled by default; a user must explicitly grant consent.

## Private database

Set `EXPERIENCE_DB_PATH`; default `~/.experience/experience.sqlite3`. Experience owns connection lifecycle, transactions, checksummed schema history and all tables in this database. The embedding cache is rebuildable. Cross-module IDs are external identifiers only; there are no foreign keys into other module databases.

## Host composition

Standalone Experience uses its module-owned HTTP clients and Docker adapter. When embedded in the application, the separate Host composition adapter may supply in-process implementations through the module's explicit ports for Task Runtime, Research, LLM Runtime, Learning and Sandbox. The Experience package itself imports no Host or sibling implementation and always owns its database, migrations and validation.

## Tests

Run `python -m pytest tests`. The suite covers clean-copy installation, fresh private schema, local records, active and unavailable HTTP contracts, lease/checkpoint validation, Sandbox consent states, and Docker isolation arguments.
