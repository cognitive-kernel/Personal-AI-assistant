"""Compatibility alias for the Host-configured Storage backup engine."""
import sys
from .host.adapters import db_backup as _implementation
sys.modules[__name__] = _implementation
