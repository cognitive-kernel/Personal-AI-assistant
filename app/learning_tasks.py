"""Compatibility facade for Host Learning learning tasks composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.learning_tasks")
