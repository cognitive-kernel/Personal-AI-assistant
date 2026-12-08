"""Host compatibility alias for the public Self Improvement module package.

Optional Sandbox integration is owned by Self Improvement and uses its versioned
HTTP consent client plus its own bounded subprocess adapter; Host objects are not
injected into the module.
"""
import sys

from ...modules import self_improvement as _module

_implementation = _module.service
sys.modules["app.self_improvement"] = _implementation
sys.modules[__name__] = _implementation
