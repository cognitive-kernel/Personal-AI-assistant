"""Host composition for Learning-owned candidate-review endpoints."""
from ....db import learning_connection
from .... import learning_candidate_channels
from ....learning_review_tasks import enqueue_candidate_review, enqueue_candidate_sandbox_review
from ....task_routes import require_loopback_client
from ....modules.learning.api.sandbox_client import execution_status as sandbox_status
from ....modules.learning.api.candidate_review_routes import (
    CandidateReviewRequest,
    CandidateSandboxReviewRequest,
    create_candidate_review_router,
)

router = create_candidate_review_router(
    learning_connection=learning_connection,
    require_client=require_loopback_client,
    sandbox_status=sandbox_status,
    learning_candidate_channels=learning_candidate_channels,
    enqueue_candidate_review=enqueue_candidate_review,
    enqueue_candidate_sandbox_review=enqueue_candidate_sandbox_review,
)
