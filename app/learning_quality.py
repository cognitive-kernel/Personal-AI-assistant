"""Compatibility adapter for the portable Quality module."""
import sys

from .modules.quality import learning_quality as _implementation

sys.modules[__name__] = _implementation
