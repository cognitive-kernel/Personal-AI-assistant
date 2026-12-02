"""Host composition adapter for the portable Cloud Resources discovery service."""
from __future__ import annotations

from ...config import defaults
from ... import task_manager, web_sources
from ...task_worker import TaskInterrupted
from ...modules import cloud_quota
from ...modules.cloud_resources import discovery

discovery.configure_runtime(
    defaults_provider=defaults,
    task_manager_provider=task_manager,
    web_sources_provider=web_sources,
    task_interrupted_error=TaskInterrupted,
    cloud_quota_provider=cloud_quota,
)
