from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from cloud_quota.api.routes import (
    OciLimitConsentRequest,
    ProviderQuotaConsentRequest,
    create_router,
)


def _fake_store(**overrides):
    defaults = {
        "get_provider_consent": lambda: {
            "enabled": False, "user_consent": False, "executable_path": "",
            "consented_at": None,
        },
        "record_provider_consent": lambda **kwargs: {"enabled": kwargs["enabled"]},
        "list_provider_quota_snapshots": lambda: [],
        "list_provider_consent_events": lambda **kwargs: [],
        "save_provider_quota_snapshot": lambda *args, **kwargs: [],
        "get_oci_limit_consent": lambda: {
            "enabled": False, "user_consent": False, "executable_path": "",
            "config_file": "", "profile": "", "region": "", "compartment_id": "",
            "consented_at": None,
        },
        "record_oci_limit_consent": lambda **kwargs: {"enabled": kwargs["enabled"]},
        "list_oci_limit_snapshots": lambda: [],
        "list_oci_limit_consent_events": lambda **kwargs: [],
        "save_oci_limit_snapshot": lambda *args, **kwargs: [],
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _endpoints(router):
    return {route.path: route.endpoint for route in router.routes}


def test_quota_router_exposes_provider_routes_and_uses_injected_store():
    calls = []
    store = _fake_store(
        get_provider_consent=lambda: {"enabled": False, "user_consent": False},
        list_provider_quota_snapshots=lambda: [{"resource": "GPU"}],
        list_provider_consent_events=lambda **kwargs: calls.append(kwargs) or [],
    )
    router = create_router(require_client=lambda: None, store=store)
    endpoints = _endpoints(router)

    result = endpoints["/api/cloud-resources/kaggle-quota"]()

    assert result["consent"]["enabled"] is False
    assert result["snapshots"] == [{"resource": "GPU"}]
    assert calls == [{"limit": 20}]
    assert {
        "/api/cloud-resources/kaggle-quota/consent",
        "/api/cloud-resources/kaggle-quota/refresh",
        "/api/cloud-resources/oci-limits",
        "/api/cloud-resources/oci-limits/consent",
        "/api/cloud-resources/oci-limits/refresh",
    } <= set(endpoints)


def test_kaggle_refresh_fails_closed_without_explicit_consent():
    fetched = []
    router = create_router(
        require_client=lambda: None,
        store=_fake_store(),
        fetch_kaggle=lambda **kwargs: fetched.append(kwargs),
    )
    endpoint = _endpoints(router)["/api/cloud-resources/kaggle-quota/refresh"]

    with pytest.raises(HTTPException) as error:
        endpoint()

    assert error.value.status_code == 409
    assert fetched == []


def test_oci_routes_never_authorize_execution():
    router = create_router(require_client=lambda: None, store=_fake_store())
    endpoints = _endpoints(router)
    result = endpoints["/api/cloud-resources/oci-limits"]()

    assert result["execution_authorized"] is False


def test_request_models_reject_non_boolean_consent_values():
    with pytest.raises(ValidationError):
        ProviderQuotaConsentRequest(enabled="yes", user_consent=True)
    with pytest.raises(ValidationError):
        OciLimitConsentRequest(enabled=True, user_consent=1)


def test_optional_cli_dependencies_have_versioned_fail_safe_contracts():
    from pathlib import Path
    manifest = (Path(__file__).resolve().parents[2] / "module.toml").read_text(encoding="utf-8")
    for value in (
        "[optional_dependencies.kaggle_cli]",
        "[optional_dependencies.oci_cli]",
        "enabled_by_default = false",
        "timeout_seconds = 10",
        "timeout_seconds = 15",
        "contract_version = 1",
        "requires_user_consent = true",
        "preserve_last_valid_snapshot",
    ):
        assert value in manifest
