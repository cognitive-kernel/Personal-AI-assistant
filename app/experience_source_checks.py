"""Compatibility alias for the Host-composed Experience source-check adapter."""
import sys

from .host.adapters import experience_source_checks as _host_adapter

sys.modules[__name__] = _host_adapter
