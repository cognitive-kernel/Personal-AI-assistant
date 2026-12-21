# Cloud Quota module

> **Release status:** `standalone = true`; clean-install Linux/Windows, runtime command, CLI consent/failure behavior, migration rollback, Host consumers, route/consent contracts and legacy database migration have passed.

Portable, host-independent parsers and opt-in read-only CLI clients for Oracle Cloud Infrastructure service limits and Kaggle account quotas.

## Install and transfer

Copy this directory into a project, then run `python -m pip install .` from this directory. Import the `cloud_quota` package. The core parsers, provider CLI clients and private SQLite store use only the Python standard library. FastAPI/Pydantic and the HTTP test client are optional in the `http` extra; the standalone server uses FastAPI/Pydantic/Uvicorn in the `server` extra.

- Core package: `python -m pip install .`
- HTTP API: `python -m pip install '.[http]'`
- Standalone server: `python -m pip install '.[server]'`
- Tests: `python -m pip install '.[test]'`

## Safety and behavior

- Parsers do not execute commands, access credentials, or persist raw provider output.
- CLI clients require both `enabled=True` and `user_consent=True` on every call.
- Commands use fixed read-only arguments, `shell=False`, bounded timeouts, and allow-listed environments.
- CLI stderr and credentials are not included in raised error messages.
- Snapshots are time-bounded; quota/limit values are account- and region-specific and are not a guarantee of provisioning availability or free-tier eligibility.

## API

- `parse_limits_json`, `fetch_service_limits`
- `parse_quota_csv`, `fetch_quota_snapshot`
- Public persistence API: `get_provider_consent`, `record_provider_consent`, `list_provider_consent_events`, `save_provider_quota_snapshot`, `list_provider_quota_snapshots`, and OCI equivalents.

## HTTP API

`cloud_quota.api.app:create_app` builds the Host-free API using module-owned loopback authentication, CLI clients, and persistence. The lower-level `create_router` remains available for embedding with an externally supplied authentication port. Both providers remain read-only and the OCI response always reports `execution_authorized: false`. Install `.[server]` and run `portable-cloud-quota` to start the loopback service at `127.0.0.1:8012`.

## Test

Run `python -m pip install '.[test]'` then `python -m pytest tests` from this directory. Packaging/import isolation is tested without importing the Host application or optional HTTP dependencies.

## Private database foundation

This module owns its SQLite database path through `CLOUD_QUOTA_DB_PATH` (default: `~/.cloud-quota/cloud_quota.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module-owned database stores Kaggle consent/audit/quota snapshots and OCI consent/audit/service-limit snapshots through checksummed migrations. Both provider domains implemented by this module (Kaggle and OCI) are fully module-owned; other Cloud Resources features remain in their separate module.

## Persisted Kaggle quota state

`provider_store.py` owns Kaggle provider consent, consent audit events, and quota snapshots. Its checksummed schema migrations run only against this module's `CLOUD_QUOTA_DB_PATH` database. The legacy Cloud Resources API is a compatibility facade and delegates both Kaggle and OCI consent/snapshot operations to this repository.

## Persisted OCI service-limit state

`provider_store.py` also owns OCI consent scope, consent audit events, and service-limit snapshots. The complete CLI/config/profile/region/compartment identity and consent generation are checked atomically before a snapshot is stored. Changing the scope or revoking consent clears cached limits. All tables are created in the Cloud Quota database, never in Cloud Resources.

## Internal package layout

- `domain/`: pure Kaggle and OCI quota models and parsers.
- `adapters/`: opt-in, read-only provider CLI clients.
- `infrastructure/`: this module's private SQLite connection and persistence implementation.
- `api/`: standalone loopback HTTP application plus an optional embeddable router factory.
- Root-level import modules remain compatibility facades for the public package API.
- `tests/domain/`, `tests/adapters/`, `tests/infrastructure/`, and `tests/api/` contain layer-specific tests.
