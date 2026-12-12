"""Public API entrypoint for Learning's application.spaced_repetition implementation."""
import sys as _sys

from ..application import spaced_repetition as _target

_sys.modules[__name__] = _target
