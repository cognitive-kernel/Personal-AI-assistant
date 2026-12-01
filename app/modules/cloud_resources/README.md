# Cloud Resources module

Portable evidence, policy and planning primitives plus the private persistence schema for Cloud Resources. Remote execution and provisioning are deliberately not authorized by this package.

## Install

Copy this directory into another project and run:

```sh
python -m pip install .
```

Import the package as `cloud_resources`.

## Portable APIs

- Provider adapters extract evidence-bound compute claims from supplied source documents.
- Candidate extraction validates HTTPS URLs and builds bounded candidate records.
- Policy assessment and selection planning fail closed and never authorize remote execution.
- `database.py` owns SQLite connections, transaction lifecycle, checksummed migrations and fail-closed handling of unknown schemas.
- `repository.py` owns validation and persistence for dry-run selection plans and candidate decisions; it can be used without the Host discovery scheduler.
- `schema.py` owns the ten-version Cloud Resources schema: candidates, discovery runs, evidence claims, review/freshness, selection plans and task lease metadata. Temporary legacy quota tables are removed by migrations 9–10 because quota persistence belongs to the separate Cloud Quota module.

## Private database

Set `CLOUD_RESOURCES_DB_PATH`; default is `~/.cloud-resources/cloud_resources.sqlite3`. The package uses `module_schema_migrations`, verifies every migration name and checksum, rejects untracked schemas without modifying them, and applies migrations transactionally.

## Host integration still pending

The full discovery service currently remains in the application adapter `app/cloud_resources.py`. It still injects Host web-source discovery, task manager/worker ownership, application configuration and Cloud Quota compatibility APIs. The portable package does not yet own the service orchestration, repositories, review workflows, routes, UI or scheduler. Therefore the module manifest correctly remains `standalone = false`; the private schema alone is not proof of full module isolation.

## Tests

Run `python -m pytest tests`. The database tests verify the complete schema, migration idempotency, foreign keys, integrity, checksum tampering and fail-closed handling of untracked tables.
