# Experience primitives

A standard-library-only package for validating and normalizing persisted HTTPS source references. Network retrieval and SSRF controls remain in the owning Research integration and are not performed by this package.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `experience`.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `EXPERIENCE_DB_PATH` (default: `~/.experience/experience.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
