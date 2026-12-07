from app.modules.learning.api import oracle_evaluation, oracles
from app.modules.learning import prerequisite_ancestors, validate_prerequisite_update


def test_learning_oracle_contracts_are_exposed_through_public_api():
    assert callable(oracles.list_oracles)
    assert callable(oracles.evaluate_candidate_claim)
    assert callable(oracle_evaluation.evaluate_oracle_cases)


def test_learning_prerequisite_graph_is_exposed_through_public_api():
    assert prerequisite_ancestors(3, [(3, 2), (2, 1)]) == {1, 2}
    validate_prerequisite_update(3, [2], [(2, 1)])
