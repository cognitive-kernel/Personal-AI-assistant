"""Compatibility alias for the portable Storage migration primitives."""
from __future__ import annotations

import sys
from app.modules.storage import schema_migrations as _implementation

sys.modules[__name__] = _implementation
