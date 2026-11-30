# AI Learning evaluation primitives

A standard-library-only package for deterministic Persian/Arabic text normalization, retrieval evaluation, and answer-quality diagnostics. Metrics are regression signals, not proof of factual correctness.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `ai_learning`.

## Tests

Run `python -m pytest tests`.

## Scope

This package contains only deterministic evaluation primitives. The private AI Learning SQLite store, checksummed schema migrations, fail-closed schema validation, environment feature gates and configurable database path are included. Browser automation, service orchestration, routes, UI, and model integration remain separate migration work.