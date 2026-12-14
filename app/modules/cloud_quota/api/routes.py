"""Portable HTTP routes for explicit, read-only Kaggle and OCI quota access."""
from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictBool

from .. import provider_store
from ..kaggle_quota_client import KaggleQuotaClientError, fetch_quota_snapshot
from ..oci_quota_client import OciQuotaClientError, fetch_service_limits


class ProviderQuotaConsentRequest(BaseModel):
    enabled: StrictBool
    user_consent: StrictBool
    executable_path: str = Field(default="", max_length=2048)


class OciLimitConsentRequest(BaseModel):
    enabled: StrictBool
    user_consent: StrictBool
    executable_path: str = Field(default="", max_length=2048)
    config_file: str = Field(default="", max_length=2048)
    profile: str = Field(default="", max_length=64)
    region: str = Field(default="", max_length=80)
    compartment_id: str = Field(default="", max_length=512)


def create_router(
    *,
    require_client: Any = None,
    store: Any = provider_store,
    fetch_kaggle: Any = fetch_quota_snapshot,
    fetch_oci: Any = fetch_service_limits,
) -> APIRouter:
    """Build quota routes from module-owned persistence and security defaults."""
    if require_client is None:
        from .security import require_loopback_client
        require_client = require_loopback_client
    if not callable(require_client):
        raise TypeError("require_client must be callable.")
    store_methods = (
        "get_provider_consent", "record_provider_consent",
        "list_provider_quota_snapshots", "list_provider_consent_events",
        "save_provider_quota_snapshot", "get_oci_limit_consent",
        "record_oci_limit_consent", "list_oci_limit_snapshots",
        "list_oci_limit_consent_events", "save_oci_limit_snapshot",
    )
    if any(not callable(getattr(store, name, None)) for name in store_methods):
        raise TypeError("Cloud Quota persistence provider is incomplete.")
    if not callable(fetch_kaggle) or not callable(fetch_oci):
        raise TypeError("Cloud Quota CLI providers must be callable.")

    router = APIRouter(
        prefix="/api/cloud-resources",
        tags=["cloud-quota"],
        dependencies=[Depends(require_client)],
    )

    @router.get("/kaggle-quota")
    def get_kaggle_quota_status() -> dict[str, Any]:
        try:
            return {
                "consent": store.get_provider_consent(),
                "snapshots": store.list_provider_quota_snapshots(),
                "consent_events": store.list_provider_consent_events(limit=20),
            }
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Kaggle quota status storage is unavailable.") from exc

    @router.patch("/kaggle-quota/consent")
    def update_kaggle_quota_consent(request: ProviderQuotaConsentRequest) -> dict[str, Any]:
        try:
            consent = store.record_provider_consent(
                enabled=request.enabled,
                user_consent=request.user_consent,
                executable_path=request.executable_path,
            )
            return {
                "consent": consent,
                "snapshots": store.list_provider_quota_snapshots(),
                "consent_events": store.list_provider_consent_events(limit=20),
            }
        except provider_store.CloudQuotaStoreError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Kaggle quota consent storage is unavailable.") from exc

    @router.post("/kaggle-quota/refresh")
    def refresh_kaggle_quota() -> dict[str, Any]:
        try:
            consent = store.get_provider_consent()
            if not consent["enabled"] or not consent["user_consent"]:
                raise HTTPException(
                    status_code=409,
                    detail="Kaggle quota access is disabled; enable it with explicit consent first.",
                )
            snapshot = fetch_kaggle(
                executable_path=consent["executable_path"],
                enabled=consent["enabled"],
                user_consent=consent["user_consent"],
            )
            snapshots = store.save_provider_quota_snapshot(
                snapshot,
                expected_executable_path=consent["executable_path"],
                expected_consented_at=consent["consented_at"],
            )
            return {
                "consent": store.get_provider_consent(),
                "snapshots": snapshots,
                "consent_events": store.list_provider_consent_events(limit=20),
            }
        except HTTPException:
            raise
        except KaggleQuotaClientError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except provider_store.CloudQuotaStoreError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Kaggle quota refresh failed safely.") from exc

    @router.get("/oci-limits")
    def get_oci_limits_status() -> dict[str, Any]:
        try:
            return {
                "consent": store.get_oci_limit_consent(),
                "snapshots": store.list_oci_limit_snapshots(),
                "consent_events": store.list_oci_limit_consent_events(limit=20),
                "execution_authorized": False,
            }
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="OCI limit status storage is unavailable.") from exc

    @router.patch("/oci-limits/consent")
    def update_oci_limit_consent(request: OciLimitConsentRequest) -> dict[str, Any]:
        try:
            consent = store.record_oci_limit_consent(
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
                "snapshots": store.list_oci_limit_snapshots(),
                "consent_events": store.list_oci_limit_consent_events(limit=20),
                "execution_authorized": False,
            }
        except provider_store.CloudQuotaStoreError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="OCI limit consent storage is unavailable.") from exc

    @router.post("/oci-limits/refresh")
    def refresh_oci_limits() -> dict[str, Any]:
        try:
            consent = store.get_oci_limit_consent()
            if not consent["enabled"] or not consent["user_consent"]:
                raise HTTPException(
                    status_code=409,
                    detail="OCI limit access is disabled; enable it with explicit consent first.",
                )
            snapshot = fetch_oci(
                executable_path=consent["executable_path"],
                config_file=consent["config_file"],
                profile=consent["profile"],
                region=consent["region"],
                compartment_id=consent["compartment_id"],
                enabled=consent["enabled"],
                user_consent=consent["user_consent"],
            )
            snapshots = store.save_oci_limit_snapshot(snapshot, expected_consent=consent)
            return {
                "consent": store.get_oci_limit_consent(),
                "snapshots": snapshots,
                "consent_events": store.list_oci_limit_consent_events(limit=20),
                "observed_at": snapshot.observed_at.isoformat(),
                "execution_authorized": False,
            }
        except HTTPException:
            raise
        except OciQuotaClientError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except provider_store.CloudQuotaStoreError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="OCI limit refresh failed safely.") from exc

    return router


__all__ = [
    "ProviderQuotaConsentRequest", "OciLimitConsentRequest", "create_router",
]
