"""Compatibility facade for Host Learning knowledge graph tasks composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.knowledge_graph_tasks")
