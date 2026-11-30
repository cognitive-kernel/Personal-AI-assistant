# Learning rubric module

Standalone standard-library-only deterministic weighted concept rubric validation and scoring, including Persian/Arabic normalization and a versioned calibration fixture.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `learning_module`.

## Scope

This is only the rubric/scoring component of Learning. Learning curriculum, candidate workflows, persistence, task handlers, model integrations, retrieval, routes and UI remain outside this slice and will be migrated separately.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `LEARNING_MODULE_DB_PATH` (default: `~/.learning/learning.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
