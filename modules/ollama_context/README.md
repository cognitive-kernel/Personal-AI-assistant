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

The JSON input fields are model_info, architecture, model_weight_bytes, available_memory_bytes, optional requested_context_tokens, optional reserve_bytes, model_is_loaded, and running_context_tokens.

## Boundaries

- The package performs no Ollama HTTP calls, host telemetry collection, process management, or model lifecycle operations.
- Callers must supply verified model metadata and current memory telemetry.
- Missing/invalid data is rejected; the package does not guess or apply an arbitrary context floor/ceiling.
- Host-specific PowerShell, Ollama API, and workflow orchestration remain outside this package.

## Validate

    python -m pip install '.[test]'
    python -m pytest -q tests
    python -m pip install build
    python -m build --wheel
