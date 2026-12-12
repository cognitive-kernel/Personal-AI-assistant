"""Public Cloud Quota HTTP API entrypoints."""
from .routes import (
    OciLimitConsentRequest,
    ProviderQuotaConsentRequest,
    create_router,
)
from .security import require_loopback_client

__all__ = [
    "OciLimitConsentRequest",
    "ProviderQuotaConsentRequest",
    "create_router",
    "require_loopback_client",
]
