# Research sources module

Portable standard-library-only public web source discovery with HTTPS-only policy, private-address rejection, redirect validation, DNS-pinned transport, disabled environment proxies, bounded response sizes/timeouts, and source-fetch diagnostics.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `research`.

## APIs

- `discover_sources(query, limit=3)`
- `fetch_public_document(url, title_hint, max_chars=6000)`
- `SourceDocument`, `SourceFetchError`, and result metadata types

## Scope

This package includes portable HTTPS source acquisition and bounded research-plan validation/generation contracts. Chat orchestration and task workers are external ports injected by the embedding application. This is a portable research library and intentionally has no application-specific HTTP routes or UI. The package owns its pinned HTTP transport and imports no Host or other module code.

## Tests

Run `python -m pytest tests`. The tests use deterministic fakes and do not require network access.


## Private database foundation

This module owns its SQLite database path through `RESEARCH_DB_PATH` (default: `~/.research/research.sqlite3`). Its local database adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It does not import the Storage module or Host database code.

The module owns a checksummed `research_plan_runs` table. The Host injects `repository.record_run` into the resumable plan runner; it stores only the goal digest, validated plan, completion counts and status, never the raw goal or answer text. `get_run` and `list_runs` provide bounded retrieval.


## Research planning

`planner.py` validates bounded, unique research steps and parses strict JSON plans. `build_plan()` receives a caller-supplied chat callable; it does not import Ollama, Chat, Task Runtime, or Host code. The host task handler remains an adapter that injects the model and source-backed research executor.


## Portable task contract

`task_contracts.py` contains bounded research-task payload validation and execution orchestration. It receives checkpoint, answer, and optional conversation-persistence callbacks from the embedding application. It does not import the host task worker, model client, chat history store, or application database. Host-specific retry classification and task-ownership enforcement remain in the host adapter.


## Resumable research plans

`plan_task.py` owns bounded multi-step research-plan execution, checkpoint validation, resume behavior, and progress reporting. Model inference, source-backed answer generation, task checkpointing, and interruption signals are injected by the Host adapter.
