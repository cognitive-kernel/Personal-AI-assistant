"""Host composition adapter for the portable Learning application service."""
from __future__ import annotations

from importlib import import_module
import sys
from types import SimpleNamespace

from app.modules.learning.infrastructure.experience_client import list_experiences
from .learning_tasks import enqueue_learning_task


class _LazyModule:
    def __init__(self, module_name: str) -> None:
        self._module_name = module_name

    def __getattr__(self, name: str):
        return getattr(import_module(self._module_name), name)

    def __setattr__(self, name: str, value) -> None:
        if name == "_module_name":
            object.__setattr__(self, name, value)
            return
        setattr(import_module(self._module_name), name, value)


from app.modules.learning.application.ports import configure_ports

configure_ports(
    db=_LazyModule("app.db"),
    ollama=_LazyModule("app.ollama"),
    web_sources=_LazyModule("app.web_sources"),
    learning_prerequisites=_LazyModule("app.learning_prerequisites"),
    factual_knowledge=_LazyModule("app.factual_knowledge"),
    knowledge_repository=_LazyModule("app.modules.knowledge.repository"),
    hardware=_LazyModule("app.hardware"),
    knowledge_base=_LazyModule("app.knowledge_base"),
    experience=_LazyModule("app.experience"),
    learning_cost_manager=_LazyModule("app.learning_cost_manager"),
    experience_read=SimpleNamespace(list_experiences=list_experiences),
    task_dispatch=SimpleNamespace(enqueue_learning_task=enqueue_learning_task),
    claim_review=_LazyModule("app.claim_review"),
    learning_durable_budget=_LazyModule("app.learning_durable_budget"),
    learning_tasks=_LazyModule("app.learning_tasks"),
    learning_candidates=_LazyModule("app.modules.learning.application.candidates"),
)

_implementation = import_module(
    "app.modules.learning.application.learning_service"
)
sys.modules[__name__] = _implementation
