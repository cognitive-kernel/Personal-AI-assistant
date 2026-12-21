# Programming module

> **Release status:** `standalone = true`; clean-install Linux/Windows, module-owned CLI/API/DB, Task Runtime and LLM Runtime HTTP contracts, optional Learning HTTP behavior, and Host task/router integration have passed.

Portable programming-assistance contracts, orchestration and HTTP API. The package validates bounded untrusted instructions, calls LLM Runtime through its module-owned versioned HTTP client, persists only redacted run metadata, and never executes generated code.

## Install

Run `python -m pip install .` from this directory. Import the package as `programming`; the installed `programming-assist` command accepts a JSON request on stdin and writes a JSON result to stdout.

## Public APIs

- `programming.validate_payload`: validate an untrusted task payload.
- `programming.execute_assistance`: validate input, call the module-owned LLM Runtime HTTP client, and persist redacted run metadata.
- `programming.api.create_router`: create the standalone `/api/programming/tasks` and versioned `/api/programming/v1/tasks/execute` endpoints using Programming-owned Task Runtime, lease, checkpoint and authentication clients.
- `programming.adapters.learning.retrieve_candidate_context`: optional versioned HTTP access to Learning observations.

## Optional Learning integration

Programming calls only `POST /api/learning/v1/chat-candidate-context` (contract version 1). The client has a bounded timeout, optional bearer token, HTTPS requirement for non-loopback endpoints, response-integrity checks, and an empty-list fallback when Learning is disabled or unavailable. Returned observations remain explicitly unverified and are added to prompts only as untrusted data; no direct database access or sibling-module import is used.

## Host integration

The Host only mounts the public Programming router and discovers its task execution endpoint from `module.toml`. Programming queues tasks through its own versioned Task Runtime HTTP client and executes them through `/api/programming/v1/tasks/execute`; lease ownership and checkpoints are verified over HTTP. Programming calls LLM Runtime over contract version 1 at `PROGRAMMING_LLM_API_BASE_URL`; the Host module registry configures this to the mounted LLM Runtime endpoint when available. The optional Learning client is disabled by default; set `PROGRAMMING_LEARNING_API_ENABLED=1` to opt in. Both integrations use module-owned HTTP clients; Host does not pass a Learning database connection, settings object, or TaskContext.

The module-owned SQLite database is controlled by `PROGRAMMING_DB_PATH` (default `~/.programming/programming.sqlite3`). It stores only SHA-256 digests of the instruction/context and a completion marker; raw prompts, source context and generated answers are never persisted.

## Standalone CLI

Set `PROGRAMMING_LLM_API_BASE_URL` to the versioned LLM Runtime service (default `http://127.0.0.1:8014`) and optionally configure the Learning HTTP integration. Then run:

```bash
printf '{"instruction":"Explain this function","context":"def f(): pass"}' | programming-assist
```

The command returns structured JSON. A temporarily unavailable LLM Runtime produces a retryable error response and exit code 75; invalid input or configuration produces a non-retryable error. The module never executes generated code. Code execution is intentionally outside this module; if introduced later, it must be delegated through the independent Sandbox contract rather than added to Programming.

## Tests

Run `python -m pytest tests`. The tests cover contracts, orchestration, route behavior, error redaction, private database isolation, installation outside the Host, and optional Learning active/unavailable behavior.

## Internal layout

- `domain/`: bounded task payload contracts.
- `application/`: model/checkpoint orchestration.
- `infrastructure/`: private SQLite database, schema and run-history repository.
- `api/`: optional HTTP transport.
- `adapters/`: independent outbound HTTP clients.
