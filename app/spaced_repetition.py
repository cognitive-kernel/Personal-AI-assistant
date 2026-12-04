"""Compatibility facade for Host Learning spaced repetition persistence adapter."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.spaced_repetition")
