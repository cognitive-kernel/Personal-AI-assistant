"""Host compatibility alias to Research's supported public chat entrypoint."""
import sys as _sys

from app.modules.research.api import chat as _target

_sys.modules[__name__] = _target
