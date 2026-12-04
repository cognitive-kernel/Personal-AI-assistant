"""Compatibility facade for Host Learning recommendations persistence adapter."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.recommendations")
