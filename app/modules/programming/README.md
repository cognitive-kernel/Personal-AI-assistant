# Programming task contracts

A standard-library-only package that validates bounded, untrusted programming instructions and source context. It does not execute generated code or contact an LLM.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `programming`.

## Tests

Run `python -m pytest tests`.

## Scope

This package contains only portable task type and payload validation. The host task handler, model adapter, queue, checkpoint and worker integration remain outside this package until independently migrated.


## Private database foundation

This module owns its SQLite database path through `PROGRAMMING_DB_PATH` (default: `~/.programming/programming.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
