"""Public API entrypoint for Learning's application.browser_learning implementation."""
import sys as _sys

from ..application import browser_learning as _target

_sys.modules[__name__] = _target
