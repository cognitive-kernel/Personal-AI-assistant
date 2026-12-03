"""Host adapter injecting the configured LLM Runtime endpoint into the module-owned pull service."""
from importlib import import_module as _import_module
import sys as _sys

from app.ollama import _base_url as _host_base_url

_implementation = _import_module(
    "app.modules.autonomous_engineering.application.model_pull"
)
_implementation._base_url = _host_base_url
_sys.modules[__name__] = _implementation
