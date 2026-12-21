# Platform Adapters

> **Release status:** `standalone = true`; clean-install Linux/Windows workflows, architecture boundary tests, Host compatibility, and live Windows PowerShell capability acceptance have passed.

Standalone Windows PowerShell discovery and cross-platform hardware/resource-capacity detection. The core uses only the Python standard library. Optional `psutil` improves CPU and memory telemetry but is not required for package installation or core imports.

## Package and install

- Distribution: `portable-platform-adapters`
- Import package: `platform_module`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional metrics extra: `python -m pip install '.[metrics]'`
- Test extra: `python -m pip install '.[test]'`

Install from this directory:

```bash
python -m pip install .
```

## Independent diagnostics

The package provides two equivalent entry points:

```bash
platform-adapters
python -m platform_module
```

Both print a JSON diagnostic document containing hardware/resource telemetry and the compatible PowerShell host when running on Windows. Unknown telemetry remains unknown; the command does not invent resource values and does not require PowerShell on non-Windows systems.

## Scope and ownership

This package owns:
- Windows PowerShell executable discovery and capability probing.
- Cross-platform CPU, RAM, GPU discovery and resource-budget calculations.
- Its private SQLite connection lifecycle and migration-history validation.

Application-wide configuration remains owned by the Host composition layer; model usage telemetry belongs to LLM Runtime. Neither is a dependency of this package. The package does not import Host or another module. Consumers may wrap the public functions in their own adapters but must not import this module's private implementation as a shared internal dependency.

## Database ownership

The module owns its SQLite path through `PLATFORM_ADAPTERS_DB_PATH` (default: `~/.platform-adapters/platform_adapters.sqlite3`). The current schema version is **0**: the database foundation intentionally has no domain tables. Initialization creates and validates the checksummed `module_schema_migrations` history table. Any future domain schema must add an ordered migration and increment the declared schema version. Untracked schemas and checksum mismatches fail closed.

The database is currently a reserved module-owned persistence boundary; hardware and PowerShell discovery are stateless and do not persist telemetry.

## Optional telemetry

Install `.[metrics]` to enable `psutil`. Without it, CPU count and GPU device discovery continue where available; CPU/RAM telemetry required by `ensure_resource_headroom` is unavailable and the resource guard fails closed rather than treating missing measurements as safe.

## Layout

- `adapters/`: hardware discovery and Windows PowerShell capability adapters.
- `infrastructure/`: module-owned SQLite database foundation.
- Root-level Python modules: compatibility facades for older imports.
- `tests/`: tests owned by this module.

## Tests

```bash
python -m pytest -q tests
```

The dedicated CI copies only this module outside the repository checkout, installs it independently on Linux and Windows, runs its owned tests, and performs a core clean-install smoke test without optional dependencies or Host imports.

## Host compatibility

The existing Host-facing compatibility modules may continue importing the public package functions. Host configuration and lifecycle decisions stay in the Host composition root; the module never imports Host configuration or state.
