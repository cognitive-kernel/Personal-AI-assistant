"""Public API entrypoint for Learning's application.source_sync implementation."""
import sys as _sys

from ..application import source_sync as _target

_sys.modules[__name__] = _target
