"""Host adapter that mounts module-owned Cloud Resources and Cloud Quota APIs."""
from __future__ import annotations

from fastapi import APIRouter

from ...modules.cloud_resources import discovery as _cloud_resources
from ...modules.cloud_resources.api import (
    CandidateReviewRequest,
    ClaimReviewRequest,
    ManualCandidateRequest,
    ResourcePlanningRequest,
    create_cloud_resources_router,
)
from ...modules.cloud_quota import fetch_quota_snapshot, fetch_service_limits
from ...modules.cloud_quota.api import (
    OciLimitConsentRequest,
    ProviderQuotaConsentRequest,
    create_router as create_cloud_quota_router,
)


class _HostCloudResourcesService:
    """Resolve legacy Host adapter symbols at call time for test/host injection."""

    def __getattr__(self, name: str):
        if name == "list_candidates":
            return _cloud_resources.list_candidates
        return getattr(_cloud_resources.get_service(), name)


def _fetch_kaggle_quota(**kwargs):
    """Resolve the current Host adapter symbol at call time for safe provider injection."""
    return fetch_quota_snapshot(**kwargs)


def _fetch_oci_limits(**kwargs):
    """Resolve the current Host adapter symbol at call time for safe provider injection."""
    return fetch_service_limits(**kwargs)


resource_router = create_cloud_resources_router(
    resource_service=_HostCloudResourcesService(),
)
quota_router = create_cloud_quota_router(
    fetch_kaggle=_fetch_kaggle_quota,
    fetch_oci=_fetch_oci_limits,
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
