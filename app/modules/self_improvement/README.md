# Self Improvement private ledger

A portable, standard-library-only SQLite store for governed proposals and immutable proposal events. It owns its database path (`SELF_IMPROVEMENT_DB_PATH`), checksummed migration history, transactions, exact schema-drift checks, integrity validation, and fail-closed handling of unknown schemas. This package slice does not import the host or another module. The full Self Improvement feature is not yet standalone: Host orchestration, GitHub integration, sandbox validation, routes, and UI remain outside the package.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `self_improvement`.

## Tests

Run `python -m pytest tests`.

## Scope

This package slice owns the proposal database and deterministic unified-diff governance validation. Its manifest remains `standalone = false` until Host orchestration, GitHub integration, sandbox validation, routes, and UI are moved behind external protocols and independently tested.
