"""Host composition facade for the AI Learning-owned dashboard router."""
import sys

from app.modules.ai_learning import ui as _implementation

sys.modules[__name__] = _implementation
