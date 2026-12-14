"""Public package entrypoint for Learning Task Runtime HTTP transport configuration."""
import sys as _sys
from ..infrastructure import task_runtime_client as _implementation

_sys.modules[__name__] = _implementation
