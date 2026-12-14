"""Host compatibility adapter for module-owned LLM Runtime usage telemetry."""
from __future__ import annotations

from typing import Any

from ...db import get_settings
from ...modules.llm_runtime import cost_estimation
from ...modules.llm_runtime import usage_metrics as _implementation

capture_task = _implementation.capture_task
current_task_id = _implementation.current_task_id


def initialize_store() -> None:
    """Preserve the host compatibility API while the module owns migrations."""
    _implementation.initialize_store()


def record_ollama_response(
    *, purpose: str, model: str, response: dict[str, Any],
    task_id: int | None = None,
) -> bool:
    """Supply host-owned pricing settings while persistence remains inside LLM Runtime."""
    estimated_cost = None
    if isinstance(response, dict) and isinstance(model, str):
        try:
            prompt_tokens, completion_tokens = _implementation.token_counts(response)
            estimate = cost_estimation.estimate_model_usage(
                get_settings(), model.strip(), prompt_tokens, completion_tokens
            )
            estimated_cost = estimate.get("estimated_cost_microusd")
        except Exception:
            estimated_cost = None
    return _implementation.record_ollama_response(
        purpose=purpose, model=model, response=response, task_id=task_id,
        estimated_cost_microusd=estimated_cost,
    )
