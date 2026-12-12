"""Host compatibility alias for Experience's public task handler API."""
import sys

from ...modules.experience import task_handlers as _implementation

sys.modules["app.experience_tasks"] = _implementation
sys.modules[__name__] = _implementation
