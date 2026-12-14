"""Compatibility alias for portable Task Runtime contracts."""
from __future__ import annotations

import sys
from app.modules.task_runtime import contracts as _implementation

sys.modules[__name__] = _implementation
