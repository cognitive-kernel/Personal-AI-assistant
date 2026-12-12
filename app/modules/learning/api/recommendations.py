"""Public API entrypoint for Learning's application.recommendations implementation."""
import sys as _sys

from ..application import recommendations as _target

_sys.modules[__name__] = _target
