# AI Learning evaluation primitives

A standard-library-only package for deterministic Persian/Arabic text normalization, retrieval evaluation, and answer-quality diagnostics. Metrics are regression signals, not proof of factual correctness.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `ai_learning`.

## Tests

Run `python -m pytest tests`.

## Scope

This package contains only deterministic evaluation primitives. The AI Learning database implementation, browser automation, service orchestration, routes, UI, and model integration remain separate migration work and are not required by this package. Environment feature gates and the configurable database path are included.