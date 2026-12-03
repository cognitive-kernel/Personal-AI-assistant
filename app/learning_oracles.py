"""Compatibility alias for Learning's module-owned curated oracle catalog."""
import sys
from app.modules.learning.domain import oracles as _implementation
sys.modules[__name__] = _implementation
