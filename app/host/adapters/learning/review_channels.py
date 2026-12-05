"""Host adapter configuring Learning storage for the module-owned review channels."""
import sys

from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)

from app.modules.learning.application import review_channels as _implementation

sys.modules[__name__] = _implementation
