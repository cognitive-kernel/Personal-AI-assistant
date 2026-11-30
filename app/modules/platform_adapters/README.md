# Platform adapters module

Standalone Windows PowerShell discovery and cross-platform hardware/resource-capacity detection. Runtime uses the Python standard library; optional `psutil` improves CPU and memory telemetry.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `platform_module`. For enhanced metrics, install `python -m pip install '.[metrics]'`.

## Scope

This is only the hardware and Windows PowerShell adapter slice. Configuration loading, usage metrics, host bootstrap and any module-specific adapter copies remain outside this package. Other modules must not import this package as a shared internal dependency; each module will own its own adapter when migrated.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `PLATFORM_ADAPTERS_DB_PATH` (default: `~/.platform-adapters/platform_adapters.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The database foundation is in place; domain tables and repositories must still be moved into this module's own migrations before its persistence boundary is considered complete.
