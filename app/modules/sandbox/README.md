# Sandbox runner module

> **Release status:** `standalone = true`; clean-install Linux/Windows, Host route/task/consumer contracts, consent/legacy schema checks, and real-Docker isolation integration have passed.

Portable bounded container execution, consent persistence/audit history, task-handler factory and versioned HTTP boundary. The runner uses digest-pinned images, no network, read-only source mounts where applicable, bounded stdin/output/timeouts, and fails closed when Docker is unavailable. It never falls back to host execution.

## Package and install

- Distribution: `portable-sandbox-runner`
- Import package: `sandbox_runner`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional HTTP API: `python -m pip install '.[http]'`
- Standalone server: `python -m pip install '.[server]'`
- Module tests: `python -m pip install '.[test]'`

Install the core from this directory:

```bash
python -m pip install .
```

## Standalone HTTP service

Install the `server` extra and run:

```bash
sandbox-server
python -m sandbox_runner
```

The service binds to loopback only by default at `127.0.0.1:8015`. It exposes the versioned Sandbox API under `/api/sandbox`. The API accepts only loopback clients; if `SANDBOX_API_TOKEN` is configured, requests must also provide the bearer token. Remote binding is not supported by this standalone service.

The route factory can also be mounted by a Host composition root, but Sandbox does not import Host code.

## External services and fail-closed behavior

- Docker Engine/CLI is optional for package installation, import and tests. It is required only to execute container workloads.
- Task Runtime is an optional HTTP service used for managed task creation, lease/checkpoint operations and terminal task ID lookup. It is accessed through a bounded module-owned HTTP client.
- Without Docker, execution remains unavailable; there is no host-execution fallback.
- Without Task Runtime configuration, managed task creation reports unavailable without partial task creation.
- Learning practical grading is orchestrated by Learning through the versioned Sandbox HTTP API; Sandbox imports no Learning code.

## Scope and ownership

The package owns:
- Digest-pinned Docker execution, cleanup and resource limits.
- Explicit user execution consent and append-only grant/revoke audit history.
- Sandbox task handlers and their lease/checkpoint interaction through Task Runtime HTTP contract v1.
- Orphan cleanup through the Task Runtime terminal-IDs HTTP contract.
- FastAPI route factory and standalone loopback service.
- Private SQLite database for consent and audit state.

Task queue ownership/control remains in Task Runtime and is accessed through HTTP. The module does not import Host, Task Runtime or Learning code.

## Database ownership

The module owns `SANDBOX_DB_PATH` (default: `~/.sandbox/sandbox.sqlite3`) and schema version 1:
- `sandbox_execution_consent`
- `sandbox_execution_consent_events`

The database adapter validates checksummed migrations and rejects untracked schema objects. Task records, leases and checkpoints remain owned by Task Runtime and are not persisted in Sandbox's database.

## Legacy migration compatibility

`api/legacy_schema.py` contains only the reviewed, versioned SQL fragment used by Host composition to move consent state out of the former shared Settings database. Sandbox runtime code does not execute this legacy fragment or connect to the Settings database.

## JavaScript runtime

The JavaScript sandbox accepts only official Node.js 22 images pinned by SHA-256 digest. Other Node.js major versions are rejected so local and CI execution use the same runtime major.

## Layout

- `application/`: execution consent and task-handler services.
- `adapters/`: bounded Docker execution and cleanup primitives.
- `infrastructure/`: private SQLite database and Task Runtime HTTP client.
- `api/`: optional FastAPI routes, security policy and legacy migration fragment.
- Root-level modules remain compatibility facades.

## Tests

```bash
python -m pip install '.[test]'
python -m pytest -q tests
```

The dedicated CI copies only this module outside the repository checkout, installs it independently on Linux and Windows, runs its owned tests, and performs a core clean-install smoke test without optional dependencies or Host imports. Tests mock Docker subprocesses and do not require a Docker daemon.
