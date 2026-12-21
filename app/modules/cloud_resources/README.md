# Cloud Resources module

> **Release status:** `standalone = true`; clean-install Linux/Windows, private schema v10, optional peer failure handling, Task Runtime lease/checkpoint contract, Research source contract, Cloud Quota read contract, and Host integration acceptance have passed.

The package owns evidence extraction, candidate discovery, review, dry-run planning, its private SQLite database, and its HTTP task execution endpoint. It never authorizes or provisions remote compute resources.

## Install and run

Install the core package with `python -m pip install .`. The core library needs only Python's standard library. To run its optional HTTP service, install `python -m pip install '.[http]'` and execute `cloud-resources-api`. The API binds only to loopback; the default port is 8015.

The module's API and CLI are public entrypoints. Copying this directory into an empty project is sufficient to install, import, initialize its database, plan, and run tests without Host or sibling-module source imports.

## Public APIs

- `cloud_resources.extract_resource_claims`, `assess_candidate`, and `build_selection_plan` provide portable evidence and policy primitives.
- `cloud_resources.repository` owns candidate and planning persistence.
- `cloud_resources.discovery` owns the discovery lifecycle and its module-owned HTTP clients.
- `cloud_resources.api.create_router` / `create_cloud_resources_router` expose the module-owned HTTP API, including `POST /api/cloud-resources/v1/tasks/execute`.
- `cloud_resources.api.app.create_app` builds the optional standalone ASGI application.

## Optional dependencies

Task Runtime, Research and Cloud Quota are accessed only over HTTP contract version 1. Their independent clients live in `infrastructure/http_clients.py`. Each dependency can be disabled using its manifest environment variable. A disabled or unreachable dependency raises a bounded, typed unavailable error; local storage, candidate review and planning continue to work. A discovery run with unavailable Research can persist a failed/partial diagnostic without crashing the application or writing unverified source records.

| Dependency | Enable flag | Default local API |
|---|---|---|
| Task Runtime | `CLOUD_RESOURCES_TASK_RUNTIME_ENABLED` | `http://127.0.0.1:8081` |
| Research | `CLOUD_RESOURCES_RESEARCH_ENABLED` | `http://127.0.0.1:8000` |
| Cloud Quota | `CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED` | `http://127.0.0.1:8012` |

Configure each endpoint using the corresponding base URL in `module.toml`. Optional bearer tokens are read from their declared environment variables. Clients enforce bounded timeouts, response-size limits and contract versions; they never import the peer module or access its database.

## Private database

Set `CLOUD_RESOURCES_DB_PATH`; the default is `~/.cloud-resources/cloud_resources.sqlite3`. The module owns all connections, transactions, checksummed migrations and fail-closed schema validation. Quota consent and snapshots belong to Cloud Quota's separate database; they are never copied or joined by Cloud Resources.

## Host composition

Host mounts the documented router and composes local Task Runtime, Research and Cloud Quota adapters through the Host adapter. A portable installation uses the module-owned versioned HTTP clients by default. In either mode, Cloud Resources owns its database and never opens a peer database or imports peer implementation from inside its package.

## Tests

Run `python -m pytest tests`. The suite covers private schema creation and upgrades, clean-copy installation, module-owned API packaging, optional HTTP clients with active and unavailable peers, and normal local operation when optional peers are disabled.
