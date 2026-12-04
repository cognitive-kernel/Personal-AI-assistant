"""Compatibility facade for Host Research task composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.research.tasks")
