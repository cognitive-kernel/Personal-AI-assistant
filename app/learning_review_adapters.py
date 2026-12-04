"""Compatibility facade for Host Learning reviewer-provider adapters."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.review_adapters")
