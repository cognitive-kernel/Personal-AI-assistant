"""Host composition for Learning's candidate-channel ledger."""
from importlib import import_module
import sys

from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)
_implementation = import_module("app.modules.learning.application.candidate_channels")
sys.modules[__name__] = _implementation
