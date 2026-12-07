from app.modules.learning.api import oracle_evaluation, oracles


def test_learning_oracle_contracts_are_exposed_through_public_api():
    assert callable(oracles.get_oracle)
    assert callable(oracle_evaluation.evaluate_oracle)
