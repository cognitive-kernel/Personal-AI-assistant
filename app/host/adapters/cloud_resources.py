"""Host composition adapter for Cloud Resources' portable module."""
from __future__ import annotations

import sys

from ... import task_manager as _host_task_runtime
from ... import web_sources as _host_research_sources
from ...modules import cloud_quota as _host_cloud_quota
from ...modules.cloud_resources import discovery as _implementation
from ...task_worker import TaskInterrupted as _HostTaskInterrupted

# Host composition uses already-running peer modules, while standalone
# distributions continue to use their versioned HTTP clients.
_implementation.task_manager = _host_task_runtime
_implementation.web_sources = _host_research_sources
_implementation._cloud_quota = _host_cloud_quota
_implementation.TaskInterrupted = _HostTaskInterrupted

sys.modules["app.cloud_resources"] = _implementation
sys.modules[__name__] = _implementation
