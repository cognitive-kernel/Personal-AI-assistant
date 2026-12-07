"""Host composition adapter for the portable Learning application service."""
from __future__ import annotations

from importlib import import_module
import sys
from types import SimpleNamespace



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


from app.modules.learning.api.ports import configure_ports

configure_ports(
    ollama=_LazyModule("app.ollama"),
    web_sources=_LazyModule("app.web_sources"),
    factual_knowledge=_LazyModule("app.factual_knowledge"),
    knowledge_repository=_LazyModule("app.modules.knowledge.repository"),
    experience=_LazyModule("app.experience"),
    claim_review=_LazyModule("app.claim_review"),
    hardware=_LazyModule("app.hardware"),
    knowledge_base=_LazyModule("app.knowledge_base"),
    learning_cost_manager=_LazyModule("app.learning_cost_manager"),
)

_implementation = import_module(
    "app.modules.learning.api.learning_service"
)
sys.modules[__name__] = _implementation
