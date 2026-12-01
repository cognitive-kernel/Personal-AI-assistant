# Cloud Resources primitives module

This standalone slice contains pure-Python evidence extraction, fail-closed provider policy assessment and resource selection planning. It does not authorize or execute remote workloads; execution authorization remains false by design.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `cloud_resources`.

## Scope

This is not the full Cloud Resources domain. Persistence, schema migrations, task ownership/leases, discovery orchestration, provider consent, quota snapshot storage, routes, UI, and provider execution adapters remain outside this slice. The independent quota package is maintained separately in `cloud_quota`.

## Tests

Run `python -m pytest tests`. Runtime uses only the Python standard library.


## Private database foundation

This module owns its SQLite database path through `CLOUD_RESOURCES_DB_PATH` (default: `~/.cloud-resources/cloud_resources.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.


## Candidate evidence extraction

`candidate_extraction.py` owns strict HTTPS URL normalization, compute-offer relevance signals, candidate-record construction, provider-domain recognition, and display-only source classification/ranking. It has no Host, database, network-fetch, or provider dependency; callers supply source-document data.
