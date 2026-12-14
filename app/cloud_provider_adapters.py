"""Compatibility alias for the portable Cloud Resources adapters."""
import sys
from app.modules.cloud_resources import cloud_provider_adapters as _implementation
sys.modules[__name__] = _implementation
