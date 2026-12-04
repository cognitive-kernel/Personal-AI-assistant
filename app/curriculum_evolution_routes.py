"""Compatibility facade for Host Learning curriculum-evolution route composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.curriculum_evolution_routes")
