"""Public API entrypoint for Learning's application.practical implementation."""
import sys as _sys

from ..application import practical as _target

_sys.modules[__name__] = _target
