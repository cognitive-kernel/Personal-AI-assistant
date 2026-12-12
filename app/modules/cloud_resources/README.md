# Cloud Resources module

> **Release status:** `standalone = false`. Do not change this until all package, runtime-dependency, migration, consumer-review, and CI acceptance gates are independently green.

The package owns evidence extraction, candidate discovery, review, dry-run planning, its private SQLite database, and its HTTP task execution endpoint. It never authorizes or provisions remote compute resources.

## Package and install

- Distribution: `portable-cloud-resource-primitives`
- Import package: `cloud_resources`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional HTTP API/server: `python -m pip install '.[http]'`
- Test dependencies: `python -m pip install '.[test]'`

Install the core package with `python -m pip install .`. To run its optional HTTP service, install the `http` extra and execute `cloud-resources-api`. The API binds only to loopback; the default port is 8015.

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

Host only discovers the manifest, supplies primitive configuration values and mounts the documented router. Task dispatch uses the versioned HTTP endpoint. No service object, callable, DB connection, repository or sibling-module implementation is injected into Cloud Resources.

## Tests

```bash
python -m pip install '.[test]'
python -m pytest -q tests
```

The dedicated CI copies only this module outside the repository checkout, installs it independently on Linux and Windows, runs its owned tests, and performs a core clean-install smoke test without optional dependencies or Host imports.
