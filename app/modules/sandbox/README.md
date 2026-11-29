# Sandbox runner module

Portable bounded container execution and cleanup primitives. The runner uses digest-pinned images, no network, read-only source mounts where applicable, bounded stdin/output/timeouts, and fails closed when Docker is unavailable. It does not fall back to host execution.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `sandbox_runner`.

## External service

Docker Engine/CLI is optional for importing and testing. It is required only to execute container workloads. No Python runtime dependencies are required.

## Scope

This is the execution-engine slice only. Consent persistence, task handlers, task ownership, routes, UI, learning practical assessments, and host policy wiring remain outside this package and will be migrated separately.

## Tests

Run `python -m pytest tests`. Tests use mocked Docker subprocesses and do not require a Docker daemon.
