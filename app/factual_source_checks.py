"""Compatibility facade for Host Knowledge source checks composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.knowledge.source_checks")
