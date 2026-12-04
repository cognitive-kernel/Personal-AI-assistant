"""Compatibility facade for Host Knowledge verification tasks composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.knowledge.verification_tasks")
