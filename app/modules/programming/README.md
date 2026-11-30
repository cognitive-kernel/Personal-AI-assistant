# Programming task contracts

A standard-library-only package that validates bounded, untrusted programming instructions and source context. It does not execute generated code or contact an LLM.

## Install

Copy this directory into another project and run `python -m pip install .`. Import from `programming`.

## Tests

Run `python -m pytest tests`.

## Scope

This package contains only portable task type and payload validation. The host task handler, model adapter, queue, checkpoint and worker integration remain outside this package until independently migrated.
