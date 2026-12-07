"""Public package entrypoint for Learning's oracle evaluation API."""
import sys as _sys
from ..domain import oracle_evaluation as _implementation

_sys.modules[__name__] = _implementation
