"""Compatibility facade for Host Learning prerequisites routes composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.prerequisites_routes")
