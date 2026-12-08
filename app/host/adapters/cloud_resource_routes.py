"""Host adapter that mounts module-owned Cloud Resources and Cloud Quota APIs."""
from __future__ import annotations

from fastapi import APIRouter

from ...modules.cloud_resources.api import (
    CandidateReviewRequest,
    ClaimReviewRequest,
    ManualCandidateRequest,
    ResourcePlanningRequest,
    create_cloud_resources_router,
)
from ...modules.cloud_quota.api.routes import (
    OciLimitConsentRequest,
    ProviderQuotaConsentRequest,
    create_router as create_cloud_quota_router,
)

resource_router = create_cloud_resources_router()
quota_router = create_cloud_quota_router()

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
]
