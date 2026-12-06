"""Host composition for the Learning-owned candidate API."""
from ....db import learning_connection
from ....task_routes import require_loopback_client
from ....modules.learning.api.candidate_routes import create_candidate_router
from ....modules.learning.domain.claim_test_coverage import (
    evaluate_claim_test_coverage,
    extract_candidate_claims,
)
from ....modules.learning.domain.oracles import (
    ORACLE_CATALOG_VERSION,
    evaluate_candidate_claim,
    list_oracles,
)

router = create_candidate_router(
    learning_connection=learning_connection,
    require_client=require_loopback_client,
    oracle_catalog_version=ORACLE_CATALOG_VERSION,
    list_oracles=list_oracles,
    evaluate_candidate_claim=evaluate_candidate_claim,
    extract_candidate_claims=extract_candidate_claims,
    evaluate_claim_test_coverage=evaluate_claim_test_coverage,
)
