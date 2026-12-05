import json

from knowledge.application.claim_review import (
    CLAIM_REVIEW_PROMPT_VERSION,
    review_answer_claims,
)


def test_claim_review_contract_uses_injected_provider_and_settings():
    source_url = "https://docs.example.org/reference"
    response = {
        "message": {"content": json.dumps({
            "overall": "supported",
            "source_conflicts": [],
            "claims": [{
                "claim": "A verified fact.",
                "verdict": "supported",
                "evidence_urls": [source_url],
                "evidence_quotes": [{"url": source_url, "quote": "A verified fact is explicitly documented here."}],
                "reason": "Directly stated.",
            }],
        })},
    }
    calls = []

    def request(path, payload, **kwargs):
        calls.append((path, payload, kwargs))
        return response

    result = review_answer_claims(
        "Question",
        f"A verified fact. Source: {source_url}",
        [{"url": source_url, "title": "Reference", "content": "A verified fact is explicitly documented here."}],
        settings={
            "learning_llm_provider": "ollama",
            "learning_ollama_model": "review-model",
            "ollama_model": "default-model",
            "learning_ollama_num_ctx": 2048,
            "ollama_num_ctx": 2048,
            "learning_ollama_num_thread": 2,
            "ollama_num_thread": 2,
            "learning_ollama_timeout_seconds": 10,
            "ollama_timeout_seconds": 10,
        },
        request=request,
        runtime_limits=lambda *_args: {"num_ctx": 2048, "cpu_threads": 2},
        detect_hardware=lambda: {},
    )
    assert result["passed"] is True
    assert result["prompt_version"] == CLAIM_REVIEW_PROMPT_VERSION
    assert calls[0][0] == "/api/chat"
