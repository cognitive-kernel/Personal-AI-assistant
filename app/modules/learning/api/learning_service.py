"""Public API entrypoint for Learning's application.learning_service implementation."""
import sys as _sys

from ..application import learning_service as _target

_sys.modules[__name__] = _target
