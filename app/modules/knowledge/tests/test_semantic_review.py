import hashlib
import json

import pytest

from knowledge import semantic_review as review


def _assessment(**overrides):
    result = {key: True for key in (
        "claim_atomic", "source_directly_addresses_claim", "scope_matches",
        "source_version_matches_claim", "runtime_environment_matches",
        "source_is_authoritative", "no_unresolved_conflict",
        "test_directly_checks_claim", "reviewer_is_independent",
    )}
    result["verdict"] = "supports"
    result.update(overrides)
    return result


def _ports(response, identity_kind="ollama_model_digest"):
    settings = {
        "factual_review_ollama_model": "reviewer:7b",
        "chat_ollama_model": "generator:7b",
    }
    def identity(purpose, model, current):
        return {
            "identity": "reviewer-digest" if model == "reviewer:7b" else "generator-digest",
            "identity_kind": identity_kind,
        }
    captured = {}
    def chat(message, **kwargs):
        captured["message"] = message
        captured.update(kwargs)
        return json.dumps(response)
    return lambda: dict(settings), identity, chat, captured


def test_adjudication_is_complete_and_fail_closed():
    assert review.adjudicate_assessment(_assessment()).accepted is True
    assert review.adjudicate_assessment(_assessment(scope_matches=False)).accepted is False
    with pytest.raises(ValueError, match="missing boolean"):
        review.adjudicate_assessment({"verdict": "supports"})


def test_version_parser_and_compatibility():
    assert review.extract_url_version("https://docs.example/3.12/reference.html") == "3.12"
    assert review.versions_compatible("3.12", "3.12.4")
    assert not review.versions_compatible("3.11", "3.12.4")


def test_review_uses_injected_ports_and_requires_attested_independent_identity():
    excerpt = "The assert statement raises AssertionError when the expression is false."
    response = {
        "verdict": "supports", "claim_atomic": True,
        "source_directly_addresses_claim": True, "scope_matches": True,
        "source_is_authoritative": True, "no_unresolved_conflict": True,
        "test_directly_checks_claim": True,
        "rationale": "The excerpt directly supports the exact claim and test.",
        "confidence": 0.95,
    }
    get_settings, identity, chat, captured = _ports(response)
    decision = review.review_claim_against_source(
        claim="An assertion raises AssertionError when false.",
        claim_hash="c" * 64, source_excerpt=excerpt,
        source_url="https://docs.python.org/3.12/reference/simple_stmts.html",
        source_hash=hashlib.sha256(excerpt.encode()).hexdigest(),
        source_version="3.12", claim_version="3.12.3",
        environment_name="python", environment_version="3.12.3",
        test_source="assert True", get_settings=get_settings,
        model_identity=identity, model_chat=chat,
    )
    assert decision.accepted is True
    assert captured["purpose"] == "factual_review"
    assert captured["model_override"] == "reviewer:7b"


def test_review_does_not_accept_unattested_model_weights():
    excerpt = "The assert statement raises AssertionError when the expression is false."
    response = {
        "verdict": "supports", "claim_atomic": True,
        "source_directly_addresses_claim": True, "scope_matches": True,
        "source_is_authoritative": True, "no_unresolved_conflict": True,
        "test_directly_checks_claim": True, "rationale": "Supported by exact evidence.",
        "confidence": 0.9,
    }
    get_settings, identity, chat, _ = _ports(response, identity_kind="remote_name_only")
    decision = review.review_claim_against_source(
        claim="An assertion raises AssertionError when false.",
        claim_hash="c" * 64, source_excerpt=excerpt,
        source_url="https://docs.python.org/3.12/reference/simple_stmts.html",
        source_hash=hashlib.sha256(excerpt.encode()).hexdigest(),
        source_version="3.12", claim_version="3.12.3",
        environment_name="python", environment_version="3.12.3",
        test_source="assert True", get_settings=get_settings,
        model_identity=identity, model_chat=chat,
    )
    assert decision.accepted is False
    assert "remote_reviewer_weights_not_attested" in decision.reasons


def test_review_rejects_source_hash_mismatch_before_inference():
    get_settings, identity, chat, _ = _ports({})
    with pytest.raises(ValueError, match="source_hash"):
        review.review_claim_against_source(
            claim="claim", claim_hash="c" * 64, source_excerpt="excerpt",
            source_url="https://docs.python.org/3.12/reference/simple_stmts.html",
            source_hash="0" * 64, source_version="3.12", claim_version="3.12",
            environment_name="python", environment_version="3.12",
            test_source="assert True", get_settings=get_settings,
            model_identity=identity, model_chat=chat,
        )
