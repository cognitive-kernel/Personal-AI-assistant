"""Host composition adapter for the portable Self Improvement HTTP API."""
from ... import self_improvement
from ...task_routes import require_loopback_client
from ...modules.self_improvement.api.routes import (
    ExplicitConfirmation,
    ProposalCreateRequest,
    RejectProposalRequest,
    create_self_improvement_router,
)

router = create_self_improvement_router(
    service=self_improvement,
    require_client=require_loopback_client,
    proposal_error=self_improvement.ProposalError,
)

# Preserve the legacy endpoint-function imports for integrations and tests.
for _route in router.routes:
    _endpoint = getattr(_route, "endpoint", None)
    if _endpoint is not None:
        globals()[_route.name] = _endpoint

__all__ = [
    "ExplicitConfirmation", "ProposalCreateRequest", "RejectProposalRequest",
    "create_self_improvement_router", "router",
    "list_proposals", "create_proposal", "get_proposal", "get_proposal_events",
    "validate_proposal", "static_check_proposal", "approve_proposal",
    "open_proposal_pull_request", "open_proposal_rollback_pull_request",
    "reject_proposal",
]
