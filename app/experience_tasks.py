"""Legacy public task-handler shim for the Experience package."""
import sys

from .modules.experience import task_handlers as _implementation

sys.modules[__name__] = _implementation
