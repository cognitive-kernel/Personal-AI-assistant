# Task Runtime contracts

Standalone standard-library-only contracts and serialization primitives for durable task processing.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `task_runtime`.

## Scope

This initial portable slice contains task status/retry constants, public error types, timezone-safe timestamp serialization, bounded JSON serialization, task-row deserialization, and a versioned keyset-pagination cursor codec. It does **not** yet contain the queue repository, SQLite persistence, lease/fencing state machine, worker, scheduler, task handlers, API routes or UI. Those components must be migrated with independent storage adapters and no imports from Host or other modules.

## Tests

Run `python -m pytest tests`.
