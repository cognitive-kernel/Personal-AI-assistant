"""Host composition adapter for the portable Self Improvement service."""
import sys

from ... import sandbox as _sandbox
from ... import sandbox_consent as _sandbox_consent
from ... import sandbox_tasks as _sandbox_tasks
from ...modules.self_improvement import service as _implementation

_implementation.configure_runtime(
    sandbox_provider=_sandbox,
    consent_provider=_sandbox_consent,
    task_provider=_sandbox_tasks,
)

# Preserve the legacy app.self_improvement module identity for old callers.
sys.modules["app.self_improvement"] = _implementation
