"""Compatibility facade for Host Learning browser learning orchestration."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.browser_learning")
