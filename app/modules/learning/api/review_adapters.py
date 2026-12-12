"""Public package entrypoint for Learning reviewer provider adapters."""
import sys as _sys
from ..infrastructure import review_adapters as _implementation

_sys.modules[__name__] = _implementation
