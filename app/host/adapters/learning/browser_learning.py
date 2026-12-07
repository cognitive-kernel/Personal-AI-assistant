"""Host composition for the Learning browser-course worker."""
from importlib import import_module
import sys

from app import db
from app.modules.learning.api.ports import configure_port

configure_port("db", db)
_implementation = import_module("app.modules.learning.api.browser_learning")
sys.modules[__name__] = _implementation
