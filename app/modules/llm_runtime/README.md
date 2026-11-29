# LLM Runtime primitives module

This package contains the independent, standard-library-only model metadata and hardware-aware context-window selection component, including its JSON CLI bridge.

## Install

Copy this directory to another project and run `python -m pip install .`. Import from `llm_runtime`.

## Scope

This is not the complete LLM Runtime module. Ollama HTTP/API clients, model lifecycle, pinned HTTP transport, configuration, hardware discovery, process control, routes, and UI remain for subsequent migration phases. The context selector itself has no Host or sibling-module imports.

## Tests

Run `python -m pytest tests`.
