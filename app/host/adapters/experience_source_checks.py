"""Host compatibility alias for Experience-owned source revalidation."""
import sys

from ...modules.experience import source_checks as _implementation

sys.modules["app.experience_source_checks"] = _implementation
sys.modules[__name__] = _implementation
