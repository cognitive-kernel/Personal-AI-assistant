"""Compatibility alias for the Host-composed Cloud Resources routes."""
import sys

from .host.adapters import cloud_resource_routes as _implementation

sys.modules[__name__] = _implementation
