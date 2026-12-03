# Cloud Resources module

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Portable evidence, policy, planning, private persistence and discovery/review HTTP route factory for Cloud Resources. Remote execution and provisioning are deliberately not authorized by this package.

## Install

Copy this directory into another project and run \`python -m pip install .\`. For the optional FastAPI router, install \`python -m pip install '.[http]'\`. Import the package as \`cloud_resources\`.

## Portable APIs

- Provider adapters extract evidence-bound compute claims from supplied source documents.
- Candidate extraction validates HTTPS URLs and builds bounded candidate records.
- Policy assessment and selection planning fail closed and never authorize remote execution.
- \`database.py\` owns SQLite connections, transaction lifecycle, checksummed migrations and fail-closed handling of unknown schemas.
- \`repository.py\` owns validation and persistence for dry-run selection plans.
- \`api.routes.create_cloud_resources_router\` owns discovery, candidate review and dry-run planning HTTP contracts. It receives service, planner, domain errors and authentication as explicit ports. Kaggle and OCI quota HTTP contracts are owned by `app/modules/cloud_quota/api/routes.py`; the Host only mounts that router and injects authentication, persistence and CLI ports.
- \`schema.py\` owns the ten-version Cloud Resources schema: candidates, discovery runs, evidence claims, review/freshness, selection plans and task lease metadata. Temporary legacy quota tables are removed by migrations 9–10 because quota persistence belongs to the separate Cloud Quota module.

## Private database

Set \`CLOUD_RESOURCES_DB_PATH\`; default is \`~/.cloud-resources/cloud_resources.sqlite3\`. The package uses \`module_schema_migrations\`, verifies every migration name and checksum, rejects untracked schemas without modifying them, and applies migrations transactionally.

## Embedding application integration

\`app/cloud_resources.py\` is a compatibility alias to \`app/modules/cloud_resources/discovery.py\`; domain orchestration and persistence are module-owned. The manifest remains \`standalone = false\` until all module-independence acceptance gates pass: the package installs without Host imports, owns its private database and exposes explicit ports for scheduling, public-source acquisition and Cloud Quota. An embedding application supplies those providers; the module owns discovery, candidate lifecycle, planning and HTTP contracts. The generic UI shell remains outside the domain package.

## Tests

Run \`python -m pytest tests\`. Database and repository tests verify the complete schema, migration idempotency, foreign keys, integrity, checksum tampering, fail-closed handling of untracked tables, evidence-screened candidate listing, optimistic content-hash review, stale-evidence rejection, approved-source claim acceptance, manual insertion and deletion safeguards.


## Internal layout

- `domain/`: candidate extraction, policy, planning and domain errors.
- `application/`: discovery orchestration and the portable application service.
- `adapters/`: provider-specific evidence extraction adapters.
- `infrastructure/`: private database, schema and repository.
- `api/`: optional HTTP route factory.
- Root-level modules remain compatibility facades.
