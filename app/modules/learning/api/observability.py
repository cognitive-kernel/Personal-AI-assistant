"""Public package entrypoint for Learning operational metrics."""
import sys as _sys
from ..application import observability as _implementation

_sys.modules[__name__] = _implementation
