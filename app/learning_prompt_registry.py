"""Compatibility exports; implementation is owned by the standalone learning_prompt_registry package."""
from learning_prompt_registry import (
    PROMPT_REGISTRY_VERSION, PromptRegistryError, fingerprint_prompt,
    list_registered_prompts, prompt_version,
)

__all__ = [
    "PROMPT_REGISTRY_VERSION", "PromptRegistryError", "fingerprint_prompt",
    "list_registered_prompts", "prompt_version",
]
