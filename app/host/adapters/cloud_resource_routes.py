"""Host composition adapter for Cloud Resources and Cloud Quota HTTP routes."""
from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool

from ... import cloud_resource_planner, cloud_resources
from ...kaggle_quota_client import KaggleQuotaClientError, fetch_quota_snapshot
from ...oci_quota_client import OciQuotaClientError, fetch_service_limits
from ...task_routes import require_loopback_client
from ...modules.cloud_resources.api.routes import (
    CandidateReviewRequest, ClaimReviewRequest, ManualCandidateRequest,
    ResourcePlanningRequest, create_cloud_resources_router,
)

resource_router = create_cloud_resources_router(
    resource_service=cloud_resources, planner=cloud_resource_planner,
    require_client=require_loopback_client,
    resource_error=cloud_resources.CloudResourceError,
    not_found_error=cloud_resources.CloudResourceNotFoundError,
    conflict_error=cloud_resources.CloudResourceConflictError,
    planning_error=cloud_resource_planner.ResourcePlanningError,
)
quota_router = APIRouter(prefix="/api/cloud-resources", tags=["cloud-resources"],
    dependencies=[Depends(require_loopback_client)])

class ProviderQuotaConsentRequest(BaseModel):
    enabled: StrictBool
    user_consent: StrictBool
    executable_path: str = Field(default="", max_length=2048)


@quota_router.get("/kaggle-quota")
def get_kaggle_quota_status() -> dict[str, Any]:
    try:
        return {
            "consent": cloud_resources.get_provider_consent(),
            "snapshots": cloud_resources.list_provider_quota_snapshots(),
            "consent_events": cloud_resources.list_provider_consent_events(limit=20),
        }
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Kaggle quota status storage is unavailable.") from exc


@quota_router.patch("/kaggle-quota/consent")
def update_kaggle_quota_consent(request: ProviderQuotaConsentRequest) -> dict[str, Any]:
    try:
        consent = cloud_resources.record_provider_consent(
            enabled=request.enabled,
            user_consent=request.user_consent,
            executable_path=request.executable_path,
        )
        return {
            "consent": consent,
            "snapshots": cloud_resources.list_provider_quota_snapshots(),
            "consent_events": cloud_resources.list_provider_consent_events(limit=20),
        }
    except cloud_resources.CloudResourceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, RuntimeError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Kaggle quota consent storage is unavailable.") from exc


@quota_router.post("/kaggle-quota/refresh")
def refresh_kaggle_quota() -> dict[str, Any]:
    try:
        consent = cloud_resources.get_provider_consent()
        if not consent["enabled"] or not consent["user_consent"]:
            raise HTTPException(
                status_code=409,
                detail="Kaggle quota access is disabled; enable it with explicit consent first.",
            )
        snapshot = fetch_quota_snapshot(
            executable_path=consent["executable_path"],
            enabled=consent["enabled"],
            user_consent=consent["user_consent"],
        )
        snapshots = cloud_resources.save_provider_quota_snapshot(
            snapshot,
            expected_executable_path=consent["executable_path"],
            expected_consented_at=consent["consented_at"],
        )
        return {
            "consent": cloud_resources.get_provider_consent(),
            "snapshots": snapshots,
            "consent_events": cloud_resources.list_provider_consent_events(limit=20),
        }
    except HTTPException:
        raise
    except KaggleQuotaClientError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except cloud_resources.CloudResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Kaggle quota refresh failed safely.") from exc



class OciLimitConsentRequest(BaseModel):
    enabled: StrictBool
    user_consent: StrictBool
    executable_path: str = Field(default="", max_length=2048)
    config_file: str = Field(default="", max_length=2048)
    profile: str = Field(default="", max_length=64)
    region: str = Field(default="", max_length=80)
    compartment_id: str = Field(default="", max_length=512)


@quota_router.get("/oci-limits")
def get_oci_limits_status() -> dict[str, Any]:
    try:
        return {
            "consent": cloud_resources.get_oci_limit_consent(),
            "snapshots": cloud_resources.list_oci_limit_snapshots(),
            "consent_events": cloud_resources.list_oci_limit_consent_events(limit=20),
            "execution_authorized": False,
        }
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="OCI limit status storage is unavailable.") from exc


@quota_router.patch("/oci-limits/consent")
def update_oci_limit_consent(request: OciLimitConsentRequest) -> dict[str, Any]:
    try:
        consent = cloud_resources.record_oci_limit_consent(
            enabled=request.enabled,
            user_consent=request.user_consent,
            executable_path=request.executable_path,
            config_file=request.config_file,
            profile=request.profile,
            region=request.region,
            compartment_id=request.compartment_id,
        )
        return {
            "consent": consent,
            "snapshots": cloud_resources.list_oci_limit_snapshots(),
            "consent_events": cloud_resources.list_oci_limit_consent_events(limit=20),
            "execution_authorized": False,
        }
    except cloud_resources.CloudResourceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (OSError, RuntimeError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="OCI limit consent storage is unavailable.") from exc


@quota_router.post("/oci-limits/refresh")
def refresh_oci_limits() -> dict[str, Any]:
    try:
        consent = cloud_resources.get_oci_limit_consent()
        if not consent["enabled"] or not consent["user_consent"]:
            raise HTTPException(
                status_code=409,
                detail="OCI limit access is disabled; enable it with explicit consent first.",
            )
        snapshot = fetch_service_limits(
            executable_path=consent["executable_path"],
            config_file=consent["config_file"],
            profile=consent["profile"],
            region=consent["region"],
            compartment_id=consent["compartment_id"],
            enabled=consent["enabled"],
            user_consent=consent["user_consent"],
        )
        snapshots = cloud_resources.save_oci_limit_snapshot(
            snapshot,
            expected_consent=consent,
        )
        return {
            "consent": cloud_resources.get_oci_limit_consent(),
            "snapshots": snapshots,
            "consent_events": cloud_resources.list_oci_limit_consent_events(limit=20),
            "observed_at": snapshot.observed_at.isoformat(),
            "execution_authorized": False,
        }
    except HTTPException:
        raise
    except OciQuotaClientError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except cloud_resources.CloudResourceError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="OCI limit refresh failed safely.") from exc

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
