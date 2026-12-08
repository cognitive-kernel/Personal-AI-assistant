"""Compatibility alias for Cloud Resources' public module package."""
import sys

from ...modules.cloud_resources.application import discovery as _implementation

sys.modules["app.cloud_resources"] = _implementation
sys.modules[__name__] = _implementation
