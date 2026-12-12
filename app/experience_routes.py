"""Legacy public API shim for the standalone Experience HTTP package."""
import sys

from .modules.experience import api as _implementation

sys.modules[__name__] = _implementation
