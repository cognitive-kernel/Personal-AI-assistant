"""Host composition for Learning's candidate-channel ledger."""
from importlib import import_module
import sys

from app import db
from app.modules.learning.api.ports import configure_port

configure_port("db", db)
_implementation = import_module("app.modules.learning.api.candidate_channels")
sys.modules[__name__] = _implementation
