"""Compatibility facade for the Learning module's source-sync service."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.source_sync")
