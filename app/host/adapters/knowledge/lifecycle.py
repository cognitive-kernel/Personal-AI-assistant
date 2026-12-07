"""Host composition for Learning-owned temporary-candidate lifecycle."""
import sys

from .... import db, web_sources, usage_metrics, ollama
from ....modules.learning.application import candidate_lifecycle as _implementation

_implementation.configure_ports(
    db=db,
    web_sources=web_sources,
    usage_metrics=usage_metrics,
    ollama=ollama,
)
sys.modules[__name__] = _implementation
