"""Compatibility facade for the Learning module's practical assessment service."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.practical")
