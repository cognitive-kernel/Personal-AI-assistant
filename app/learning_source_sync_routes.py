"""Compatibility facade for Host Learning source sync routes composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.source_sync_routes")
