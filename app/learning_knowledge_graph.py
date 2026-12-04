"""Compatibility facade for the Learning module's knowledge-graph service."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.knowledge_graph")
