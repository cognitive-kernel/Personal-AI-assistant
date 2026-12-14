from app.modules.learning.api import oracle_evaluation, oracles
from app.modules.learning.api.candidates import router as candidate_router
from app.modules.learning import prerequisite_ancestors, validate_prerequisite_update
from app.modules.learning.api import claim_test_coverage
from app.modules.learning.api import task_runtime_client
from app.modules.learning.api import legacy_candidates_migration
from app.modules.learning.api import candidate_failures, observability, review_adapters


def test_learning_oracle_contracts_are_exposed_through_public_api():
    assert callable(oracles.list_oracles)
    assert callable(oracles.evaluate_candidate_claim)
    assert callable(oracle_evaluation.evaluate_oracle_cases)


def test_learning_prerequisite_graph_is_exposed_through_public_api():
    assert prerequisite_ancestors(3, [(3, 2), (2, 1)]) == {1, 2}
    validate_prerequisite_update(3, [2], [(2, 1)])


def test_learning_claim_coverage_is_exposed_through_public_api():
    assert callable(claim_test_coverage.evaluate_claim_test_coverage)
    assert callable(claim_test_coverage.extract_candidate_claims)


def test_learning_task_runtime_http_client_is_exposed_through_public_api():
    assert callable(task_runtime_client.create_managed_task)
    assert callable(task_runtime_client.get_task)
    assert callable(task_runtime_client.list_tasks)
    assert callable(task_runtime_client.is_configured)


def test_learning_legacy_candidate_migration_is_exposed_through_public_api():
    assert callable(legacy_candidates_migration.migrate_legacy_chat_candidates)


def test_learning_host_compatibility_contracts_are_exposed_through_public_api():
    assert callable(candidate_failures.record_candidate_test_failure)
    assert callable(observability.collect_learning_operational_metrics)
    assert callable(review_adapters.list_reviewers)


def test_retained_knowledge_lookup_uses_fixed_path_contract():
    assert any(
        route.path == "/api/learning/v1/retained-knowledge/get"
        and "POST" in (route.methods or ())
        for route in candidate_router.routes
    )
