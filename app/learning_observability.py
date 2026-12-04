"""Compatibility facade for the Learning module's operational metrics."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.modules.learning.application.observability")
