"""Legacy public source-check shim for the Experience package."""
import sys

from .modules.experience import source_checks as _implementation

sys.modules[__name__] = _implementation
