# Learning rubric module

Standalone standard-library-only deterministic weighted concept rubric validation and scoring, including Persian/Arabic normalization and a versioned calibration fixture.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `learning_module`.

## Scope

This is only the rubric/scoring component of Learning. Learning curriculum, candidate workflows, persistence, task handlers, model integrations, retrieval, routes and UI remain outside this slice and will be migrated separately.

## Tests

Run `python -m pytest tests`.
