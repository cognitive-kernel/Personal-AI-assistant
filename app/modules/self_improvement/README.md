# Self Improvement private ledger

A standalone, standard-library-only SQLite store for governed proposals and immutable proposal events. It owns its database path (`SELF_IMPROVEMENT_DB_PATH`), checksummed migration history, transactions, and fail-closed handling of unknown schemas. It does not import the host or another module.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `self_improvement`.

## Tests

Run `python -m pytest tests`.

## Scope

This package currently owns the proposal database only. Proposal validation, GitHub integration, sandbox validation, routes, UI, and orchestration remain to be migrated behind standalone adapters.
