"""Host composition adapter for the portable LLM Runtime provider service."""
from __future__ import annotations

from ... import db, hardware, usage_metrics
from ...modules.llm_runtime import ollama as _implementation

_implementation.configure_runtime(
    settings_provider=lambda: db.get_settings(),
    hardware_provider=hardware,
    usage_recorder=lambda **kwargs: usage_metrics.record_ollama_response(**kwargs),
)
