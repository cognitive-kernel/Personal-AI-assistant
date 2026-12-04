"""Compatibility facade for Host Learning durable budget persistence adapter."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.durable_budget")
