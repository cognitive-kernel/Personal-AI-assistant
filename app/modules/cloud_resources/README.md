# Cloud Resources primitives module

This standalone slice contains pure-Python evidence extraction, fail-closed provider policy assessment and resource selection planning. It does not authorize or execute remote workloads; execution authorization remains false by design.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `cloud_resources`.

## Scope

This is not the full Cloud Resources domain. Persistence, schema migrations, task ownership/leases, discovery orchestration, provider consent, quota snapshot storage, routes, UI, and provider execution adapters remain outside this slice. The independent quota package is maintained separately in `cloud_quota`.

## Tests

Run `python -m pytest tests`. Runtime uses only the Python standard library.
