"""Host composition for Research chat's optional runtime capabilities."""
import sys

from .... import chat_audit, experience, experience_capture_consent, learning, ollama
from ....modules.research.application import chat as _implementation

_implementation.configure_ports(
    chat_audit=chat_audit,
    experience=experience,
    experience_capture_consent=experience_capture_consent,
    learning=learning,
    ollama=ollama,
)
sys.modules[__name__] = _implementation
