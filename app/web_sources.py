"""Compatibility alias to the portable Research source-discovery module."""
import sys
from app.modules.research import web_sources as _implementation

sys.modules[__name__] = _implementation
