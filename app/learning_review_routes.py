"""Compatibility facade for Host Learning review routes composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.review_routes")
