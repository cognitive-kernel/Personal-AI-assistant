"""Compatibility facade for Host Knowledge lifecycle routes composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.knowledge.lifecycle_routes")
