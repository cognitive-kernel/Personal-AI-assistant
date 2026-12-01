# Self Improvement private ledger

A portable, standard-library-only SQLite store for governed proposals and immutable proposal events. It owns its database path (`SELF_IMPROVEMENT_DB_PATH`), checksummed migration history, transactions, exact schema-drift checks, integrity validation, and fail-closed handling of unknown schemas. This package slice does not import the host or another module. Proposal creation, reads, lifecycle compare-and-swap transitions, and immutable event persistence are owned by `repository.py`. The full Self Improvement feature is not yet standalone: Host orchestration, GitHub integration and sandbox validation remain outside the package. The HTTP route factory is module-owned and optional; UI remains part of the Host shell.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `self_improvement`.

## Optional HTTP API

Install `python -m pip install '.[http]'` to use `self_improvement.api.routes.create_self_improvement_router`. The route factory receives the proposal service, authentication dependency and domain exception type as explicit ports; it imports no Host, Sandbox or GitHub implementation. The Host compatibility adapter composes the existing service and loopback authentication.

## Tests

Run `python -m pytest tests`.

## Scope

This package slice owns the proposal database and deterministic unified-diff governance validation. Its manifest remains `standalone = false` until Host orchestration, GitHub integration and sandbox validation are moved behind external protocols and independently tested.
