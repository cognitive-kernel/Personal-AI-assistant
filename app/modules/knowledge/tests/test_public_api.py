from app.modules.knowledge.api.claim_review import review_answer_claims
from app.modules.knowledge.api.verification import (
    FACTUAL_VERIFY_TASK_TYPE,
    build_handler,
    get_verification_candidate,
    validate_test_harness,
)


def test_knowledge_host_contracts_are_exposed_by_public_api():
    assert callable(review_answer_claims)
    assert FACTUAL_VERIFY_TASK_TYPE == "factual.verify_claim"
    assert callable(build_handler)
    assert callable(get_verification_candidate)
    assert callable(validate_test_harness)
