"""Host composition adapter for Cloud Resources and Cloud Quota HTTP routes."""
from __future__ import annotations

from fastapi import APIRouter

from ... import cloud_resource_planner, cloud_resources
from ...task_routes import require_loopback_client
from ...modules.cloud_resources.api.routes import (
    CandidateReviewRequest, ClaimReviewRequest, ManualCandidateRequest,
    ResourcePlanningRequest, create_cloud_resources_router,
)
from ...modules.cloud_quota import (
    fetch_quota_snapshot,
    fetch_service_limits,
    provider_store,
)
from ...modules.cloud_quota.api.routes import (
    OciLimitConsentRequest,
    ProviderQuotaConsentRequest,
    create_router as create_cloud_quota_router,
)

resource_router = create_cloud_resources_router(
    resource_service=cloud_resources, planner=cloud_resource_planner,
    require_client=require_loopback_client,
    resource_error=cloud_resources.CloudResourceError,
    not_found_error=cloud_resources.CloudResourceNotFoundError,
    conflict_error=cloud_resources.CloudResourceConflictError,
    planning_error=cloud_resource_planner.ResourcePlanningError,
)

def _fetch_quota_snapshot(**kwargs):
    """Resolve the current Host-injected Kaggle adapter at request time."""
    return fetch_quota_snapshot(**kwargs)


def _fetch_service_limits(**kwargs):
    """Resolve the current Host-injected OCI adapter at request time."""
    return fetch_service_limits(**kwargs)


quota_router = create_cloud_quota_router(
    require_client=require_loopback_client,
    store=provider_store,
    fetch_kaggle=_fetch_quota_snapshot,
    fetch_oci=_fetch_service_limits,
)

router = APIRouter()
router.include_router(resource_router)
router.include_router(quota_router)

for _route in router.routes:
    _endpoint = getattr(_route, "endpoint", None)
    if _endpoint is not None:
        globals()[_route.name] = _endpoint

__all__ = [
    "router", "resource_router", "quota_router", "ResourcePlanningRequest",
    "ManualCandidateRequest", "CandidateReviewRequest", "ClaimReviewRequest",
    "ProviderQuotaConsentRequest", "OciLimitConsentRequest",
    "fetch_quota_snapshot", "fetch_service_limits",
]
