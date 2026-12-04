"""Compatibility facade for Host Learning candidate-channel ledger adapter."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.learning.candidate_channels")
