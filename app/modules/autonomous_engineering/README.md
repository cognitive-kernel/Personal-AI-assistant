# Autonomous Engineering primitives

This package contains strict Pydantic request contracts, stable protocol constants, and standard-library-only workflow log redaction/root-cause extraction.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `engineering_module`.

## Scope

This is not the full Autonomous Engineering module. Task ownership/fencing, lease lifecycle, checkpoint/state broker, process runner, GitHub/Codex adapters, persistence, orchestration, routes, UI, scripts and operational docs remain outside this slice and will be migrated in later phases.

## Tests

Run `python -m pytest tests`.
