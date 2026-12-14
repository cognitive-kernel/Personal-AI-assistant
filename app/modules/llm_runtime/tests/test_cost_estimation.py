import pytest

from llm_runtime.cost_estimation import estimate_model_usage, model_cost_profiles


def test_unknown_model_rates_are_not_invented():
    result = estimate_model_usage({}, "local-model", 1000, 500)
    assert result["estimated_cost_microusd"] is None
    assert result["estimated_energy_wh"] is None
    assert result["cost_status"] == "unknown_rate"


def test_configured_cost_and_energy_rates_are_applied_exactly():
    settings = {
        "learning_model_cost_profiles": {
            "provider-model": {
                "provider": "configured-provider",
                "input_cost_microusd_per_1k_tokens": 1000,
                "output_cost_microusd_per_1k_tokens": 2000,
                "quality_score": 0.9,
                "energy_wh_per_1k_tokens": 0.5,
            }
        }
    }
    result = estimate_model_usage(settings, "provider-model", 1500, 500)
    assert result["estimated_cost_microusd"] == 2500
    assert result["estimated_energy_wh"] == 1.0
    assert result["provider"] == "configured-provider"


@pytest.mark.parametrize("bad_rate", [-1, True, float("nan"), "unknown"])
def test_invalid_rates_are_ignored(bad_rate):
    settings = {
        "learning_model_cost_profiles": {
            "bad-model": {
                "input_cost_microusd_per_1k_tokens": bad_rate,
                "output_cost_microusd_per_1k_tokens": 1,
                "quality_score": 0.9,
            }
        }
    }
    assert model_cost_profiles(settings) == {}
    assert estimate_model_usage(settings, "bad-model", 10, 10)["cost_status"] == "unknown_rate"


@pytest.mark.parametrize("tokens", [-1, True, 1.5, "10"])
def test_invalid_token_counts_are_rejected(tokens):
    with pytest.raises(ValueError):
        estimate_model_usage({}, "model", tokens, 0)
