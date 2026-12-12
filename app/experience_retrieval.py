"""Legacy public retrieval shim for the Experience package."""
import sys

from .modules.experience import retrieval as _implementation

sys.modules[__name__] = _implementation
