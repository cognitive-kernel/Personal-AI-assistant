"""Compatibility alias for the portable Cloud Resources policy."""
import sys
from app.modules.cloud_resources import cloud_resource_policy as _implementation
sys.modules[__name__] = _implementation
