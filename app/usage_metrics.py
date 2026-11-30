"""Host compatibility adapter for module-owned LLM Runtime usage telemetry."""
from __future__ import annotations

from typing import Any

from .db import get_settings
from . import learning_cost_manager
from .modules.llm_runtime import usage_metrics as _implementation

capture_task = _implementation.capture_task
current_task_id = _implementation.current_task_id


def record_ollama_response(
    *, purpose: str, model: str, response: dict[str, Any],
    task_id: int | None = None,
) -> bool:
    """Supply host-owned pricing settings while persistence remains inside LLM Runtime."""
    estimated_cost = None
    if isinstance(response, dict) and isinstance(model, str):
        try:
            estimate = learning_cost_manager.estimate_model_usage(
                get_settings(), model.strip(),
                _implementation._metric(response, "prompt_eval_count"),
                _implementation._metric(response, "eval_count"),
            )
            estimated_cost = estimate.get("estimated_cost_microusd")
        except Exception:
            estimated_cost = None
    return _implementation.record_ollama_response(
        purpose=purpose, model=model, response=response, task_id=task_id,
        estimated_cost_microusd=estimated_cost,
    )
