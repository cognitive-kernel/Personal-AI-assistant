"""Compatibility alias for the Host-configured Storage backup scheduler."""
import sys

from .host.adapters import backup_scheduler as _implementation

sys.modules[__name__] = _implementation
