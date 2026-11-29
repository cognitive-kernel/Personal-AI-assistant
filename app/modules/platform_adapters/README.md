# Platform adapters module

Standalone Windows PowerShell discovery and cross-platform hardware/resource-capacity detection. Runtime uses the Python standard library; optional `psutil` improves CPU and memory telemetry.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `platform_module`. For enhanced metrics, install `python -m pip install '.[metrics]'`.

## Scope

This is only the hardware and Windows PowerShell adapter slice. Configuration loading, usage metrics, host bootstrap and any module-specific adapter copies remain outside this package. Other modules must not import this package as a shared internal dependency; each module will own its own adapter when migrated.

## Tests

Run `python -m pytest tests`.
