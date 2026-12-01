# Cloud Resources primitives module

This standalone slice contains pure-Python evidence extraction, fail-closed provider policy assessment and resource selection planning. It does not authorize or execute remote workloads; execution authorization remains false by design.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `cloud_resources`.

## Scope

This is not yet the full Cloud Resources service. The package now owns the complete 10-version discovery/selection schema and private database lifecycle, plus extraction, policy, planning and candidate APIs. Host discovery orchestration and its SQL repository functions still need to move into this package. Provider consent and quota snapshot storage are owned separately by `cloud_quota`; task ownership remains an injected Host port.

## Tests

Run `python -m pytest tests`. Runtime uses only the Python standard library.


## Private database foundation

This module owns its SQLite database path through `CLOUD_RESOURCES_DB_PATH` (default: `~/.cloud-resources/cloud_resources.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The module owns four domain tables through migrations 1–10. When opening a database created by the legacy Host migration registry, it adopts the old migration history only after verifying every migration ID/checksum, the exact SQLite schema signature, integrity, and foreign keys. Adoption creates a module-owned migration ledger without rewriting or deleting domain rows. New upgrades are backed up before applying and validated after commit.


## Candidate evidence extraction

`candidate_extraction.py` owns strict HTTPS URL normalization, compute-offer relevance signals, candidate-record construction, provider-domain recognition, and display-only source classification/ranking. It has no Host, database, network-fetch, or provider dependency; callers supply source-document data.
