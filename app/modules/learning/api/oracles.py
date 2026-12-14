"""Public package entrypoint for Learning's curated oracle catalog."""
import sys as _sys
from ..domain import oracles as _implementation

_sys.modules[__name__] = _implementation
