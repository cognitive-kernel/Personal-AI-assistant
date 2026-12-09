# Research sources module

Portable Research package with HTTPS-only public source discovery, private-address rejection, redirect validation, DNS-pinned transport, bounded planning and task contracts, checksummed plan-run history, module-owned Chat and Task Runtime HTTP clients, and an independently runnable optional FastAPI API.

## Install

Copy this directory into another project and run:

```bash
python -m pip install .
```

The core library uses only the Python standard library. Import from `research`.

Install optional capabilities as needed:

```bash
python -m pip install '.[http]'          # FastAPI/Pydantic HTTP routes
python -m pip install '.[server]'        # HTTP routes and Uvicorn server
python -m pip install '.[observability]' # OpenTelemetry API
python -m pip install '.[test]'          # module test dependencies
```

## APIs

- `research.discover_sources(query, limit=3)` and `research.fetch_public_document(url, title_hint, max_chars=6000)` provide public-source acquisition.
- `research.build_plan()`, `research.parse_plan_response()`, and validation functions provide bounded planning.
- `research.run_research_task()` and `research.run_research_plan_task()` expose portable task contracts.
- `research.api.create_router()` builds the optional Research task and plan API.
- `research.api.create_source_router()` builds the optional source API.
- `research.api.handle_research_task(...)` runs a task using primitive task identity and module-owned external clients.

Importing the core package does not import FastAPI, Pydantic, Uvicorn, or OpenTelemetry. API imports require the `http` extra.

## Scope

This package owns source acquisition, planning, task contracts, plan-run history, API validation, loopback authentication, and its own HTTP clients. Chat conversations and Task Runtime task creation, lookup, and checkpoint persistence cross versioned HTTP contracts; local Ollama inference is accessed through a Research-owned client. No Host callback or sibling-module Python import is required for Research runtime behavior. The API can run without Chat or Task Runtime installed; conversation-backed features and task execution return controlled unavailable responses when those services are disabled. There is no Research-specific UI; the application shell calls these API routes.

## Private database foundation

This module owns its SQLite database path through `RESEARCH_DB_PATH` (default: `~/.research/research.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The module owns a checksummed `research_plan_runs` table. The private repository stores only the goal digest, validated plan, completion counts and status, never the raw goal or answer text. `get_run` and `list_runs` provide bounded retrieval.

## Research planning

`planner.py` validates bounded, unique research steps and parses strict JSON plans. `build_plan()` receives a caller-supplied chat callable; it does not import Ollama, Chat, Task Runtime, or Host code. The Research application binds model inference, Task Runtime lease validation, checkpointing, and conversation persistence to module-owned clients. Task Runtime workers dispatch to the Research execution endpoint over versioned HTTP; Host only discovers that endpoint from module.toml.

## Portable task contract

`task_contracts.py` contains bounded research-task payload validation and execution orchestration. The Research application binds checkpoint, answer, and conversation-persistence operations to its own Task Runtime, Ollama, and Chat HTTP clients. The domain contract does not import the host task worker, model client, chat history store, or application database. Retry classification and task-ownership enforcement are implemented inside Research; the Host does not pass TaskContext or callbacks.

## Resumable research plans

`plan_task.py` owns bounded multi-step research-plan execution, checkpoint validation, resume behavior, and progress reporting. Model inference, lease validation, and task checkpointing are bound by the Research application through its own clients. The versioned `/api/research/v1/tasks/execute` endpoint accepts primitive task identity and returns a versioned result envelope.

## Internal layout

- `domain/`: bounded planning and task contracts.
- `application/`: resumable plan execution.
- `adapters/`: public-source acquisition and DNS-pinned HTTP transport.
- `infrastructure/`: private database, schema and plan-run repository.
- `api/`: optional HTTP transport, request validation, loopback/bearer authentication, and public module exports.
- Root-level modules remain compatibility facades.

Research chat orchestration is owned by `application/chat.py`. It uses module-owned HTTP clients for Chat audit, Experience memory/consent and local Ollama inference, plus a Research-owned copy of conservative factual-domain classification. Missing optional endpoints degrade to a localized model-unavailable response or empty memory; no Host object is required.
