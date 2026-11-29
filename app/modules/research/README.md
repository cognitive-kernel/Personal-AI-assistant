# Research sources module

Portable standard-library-only public web source discovery with HTTPS-only policy, private-address rejection, redirect validation, DNS-pinned transport, disabled environment proxies, bounded response sizes/timeouts, and source-fetch diagnostics.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `research`.

## APIs

- `discover_sources(query, limit=3)`
- `fetch_public_document(url, title_hint, max_chars=6000)`
- `SourceDocument`, `SourceFetchError`, and result metadata types

## Scope

This package is the portable web-source acquisition component only. Research planning, chat orchestration, task workers, persistence, API routes, and UI remain outside this migration slice. The package owns its own pinned HTTP transport implementation and imports no host or other module code.

## Tests

Run `python -m pytest tests`. The tests use deterministic fakes and do not require network access.
