"""Compatibility alias for the portable Cloud Resources planner."""
import sys
from app.modules.cloud_resources import cloud_resource_planner as _implementation
sys.modules[__name__] = _implementation
