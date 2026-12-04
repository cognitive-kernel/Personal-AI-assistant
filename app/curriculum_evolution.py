"""Compatibility facade for Host Learning curriculum evolution persistence adapter."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.curriculum_evolution")
