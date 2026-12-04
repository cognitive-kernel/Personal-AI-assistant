"""Compatibility facade for Host Research chat composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.research.chat")
