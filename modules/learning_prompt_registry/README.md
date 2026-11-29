# Learning Prompt Registry

A standalone, dependency-free registry for versioned prompt roles and deterministic SHA-256 fingerprints of canonical JSON invocation payloads.

## Install

    python -m pip install .

## API

    from learning_prompt_registry import (
        prompt_version, fingerprint_prompt, list_registered_prompts,
    )

    version = prompt_version("lesson_generation")
    fingerprint = fingerprint_prompt(
        "lesson_generation", version,
        {"system_prompt": "...", "user_prompt": "..."},
    )

The registry rejects unknown roles, mismatched versions, non-JSON values, and non-finite numbers. The hash binds the role, semantic version, and exact canonical payload. Bump the registered semantic version when the prompt contract changes.

## Boundaries

- No dependency on the host application, database, web framework, model provider, or prompt execution runtime.
- No network access, persistence, or model invocation.
- The registry records identity and reproducibility metadata; it does not certify prompt quality or factual correctness.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel
