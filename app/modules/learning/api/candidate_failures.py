"""Public package entrypoint for Learning candidate failure policy."""
import sys as _sys
from ..application import candidate_failures as _implementation

_sys.modules[__name__] = _implementation
