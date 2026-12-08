"""Host compatibility alias for Experience-owned retrieval."""
import sys

from ...modules.experience import retrieval as _implementation

sys.modules["app.experience_retrieval"] = _implementation
sys.modules[__name__] = _implementation
