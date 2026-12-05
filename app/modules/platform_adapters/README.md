# Platform adapters module

> **Release status:** `standalone = false` in `module.toml`. An isolated package-install test does not establish full module independence; keep this flag false until ownership, import boundaries, optional-dependency behavior, migrations, clean-project installation, and full CI acceptance all pass.

Standalone Windows PowerShell discovery and cross-platform hardware/resource-capacity detection. Runtime uses the Python standard library; optional `psutil` improves CPU and memory telemetry.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `platform_module`. For enhanced metrics, install `python -m pip install '.[metrics]'`.

## Scope

This package's complete ownership scope is Windows PowerShell discovery and cross-platform hardware/resource-capacity detection. Application-wide configuration remains owned by the Host composition layer; model usage telemetry belongs to LLM Runtime. Neither is a dependency of this package. The package does not import Host or another module and is independently installable. Other modules must not import it as a shared internal dependency; each consumer owns its own adapter implementation.

## Tests

Run `python -m pytest tests`.


## Private database foundation

This module owns its SQLite database path through `PLATFORM_ADAPTERS_DB_PATH` (default: `~/.platform-adapters/platform_adapters.sqlite3`). The local `database.py` adapter contains its own connection lifecycle, transaction handling, versioned migration history, checksums, and fail-closed handling of untracked schemas. It deliberately does not import the Storage module or any Host database code.

The hardware and PowerShell capabilities are stateless and require no domain tables. The module-owned SQLite adapter is available for future module-owned diagnostics or settings, and can be initialized independently; it does not share Storage or Host state.


## Internal layout

- `adapters/`: hardware discovery and Windows PowerShell capability adapters.
- `infrastructure/`: the module-owned SQLite database adapter.
- Root-level Python modules remain compatibility facades for existing imports.
