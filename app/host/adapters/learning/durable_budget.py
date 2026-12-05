"""Host composition for Learning durable budget accounting."""
from importlib import import_module
import sys

from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)
_implementation = import_module("app.modules.learning.application.durable_budget")
sys.modules[__name__] = _implementation
