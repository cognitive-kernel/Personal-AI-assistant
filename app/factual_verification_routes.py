"""Compatibility alias for the Host-composed factual-verification routes."""
import sys

from .host.adapters import factual_verification_routes as _implementation

sys.modules[__name__] = _implementation
