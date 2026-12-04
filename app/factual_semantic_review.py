"""Compatibility facade for Host Knowledge semantic-review composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.knowledge.semantic_review")
