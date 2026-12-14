"""Host compatibility entrypoint; implementation is owned by Autonomous Engineering."""
from __future__ import annotations

from importlib import import_module
from pathlib import Path
import runpy
import sys

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_TARGET = "app.modules.autonomous_engineering.scripts.autonomous_engineering_pending_pr_recovery"
if __name__ == "__main__":
    runpy.run_module(_TARGET, run_name="__main__")
else:
    _implementation = import_module(_TARGET)
    _parent_name, _, _child_name = __name__.rpartition(".")
    _parent = sys.modules.get(_parent_name)
    if _parent is not None:
        setattr(_parent, _child_name, _implementation)
    sys.modules[__name__] = _implementation
