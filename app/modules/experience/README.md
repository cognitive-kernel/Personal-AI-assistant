# Experience primitives

A standard-library-only package for validating and normalizing persisted HTTPS source references. Network retrieval and SSRF controls remain in the owning Research integration and are not performed by this package.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `experience`.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `EXPERIENCE_DB_PATH` (default: `~/.experience/experience.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module-owned database now stores auto-capture consent state and audit events. Other Experience domain tables and repositories remain to be migrated.


## Independent auto-capture consent

`consent.py` owns opt-in research-chat capture consent and append-only grant/revoke audit events in the `EXPERIENCE_DB_PATH` database. It fails closed when the private store is unavailable. Settings migration 7 transfers any active consent and audit history through independent SQLite connections before removing the legacy Settings tables.


## Independent source revalidation history

`source_checks.py` owns source-check fingerprints and outcomes in the Experience database. It has no imports from the host, Research, or another module; parent-record lookup, URL policy enforcement, and HTTPS document retrieval are injected by the embedding application. The database stores only a content fingerprint and bounded metadata, not full page contents. A changed source never marks an experience as verified.


## Independent retrieval feedback

`feedback.py` owns explicit positive/negative retrieval feedback in the Experience database. It stores the experience ID as an external identifier without a cross-database foreign key. The host injects a status lookup before writes/deletes; the package itself has no dependency on the host or the experience-record repository.
