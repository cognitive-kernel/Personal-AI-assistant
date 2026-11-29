# Ollama Context

A standalone, standard-library-only Python package that selects a safe Ollama context window using the model's declared architecture/context/KV-cache metadata and the host's available memory. Invalid or incomplete metadata fails closed.

## Install

    python -m pip install .

## Python API

    from ollama_context import select_context_window

    selection = select_context_window(
        model_info=model_info,
        architecture="llama",
        model_weight_bytes=model_weight_bytes,
        available_memory_bytes=available_memory_bytes,
        requested_context_tokens=32768,
    )
    print(selection["selected_context_tokens"])

## CLI

    python -m ollama_context --input-file context-selection.json
    # or, after installation:
    ollama-context --input-file context-selection.json

The context selector JSON fields are model_info, architecture, model_weight_bytes, available_memory_bytes, optional requested_context_tokens, optional reserve_bytes, model_is_loaded, and running_context_tokens. The lifecycle API exposes temporary_context_model_name and cleanup_temporary_context_model; the CLI is ollama-temporary-context. Legacy numeric aliases are audited by cleanup_legacy_context_variants; destructive deletion requires the explicit --delete-confirmed-legacy option and the default is audit-only.

## Boundaries

- The package performs no Ollama HTTP calls, host telemetry collection, process management, or model lifecycle operations.
- Callers must supply verified model metadata and current memory telemetry.
- Missing/invalid data is rejected; the package does not guess or apply an arbitrary context floor/ceiling.
- Host-specific PowerShell and workflow orchestration remain outside this package. The optional lifecycle API accepts an injected request function for tests/hosts; its default transport talks only to the local Ollama endpoint and refuses redirects.
- Run-owned temporary model cleanup validates run ID, attempt, nonce, saved context, base-model presence, unload state, and deletion before reporting success.

## Validate

    python -m pip install '.[test]'
    python -m pytest -q tests
    python -m pip install build
    ollama-temporary-context --help
    ollama-legacy-cleanup --help
    python -m build --wheel
