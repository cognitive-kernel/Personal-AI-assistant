from dataclasses import dataclass
import json
import pytest
from cloud_resources import candidate_extraction as extraction

@dataclass
class Document:
    url: str
    title: str
    text: str

def test_normalize_public_https_source_and_strip_fragment():
    assert extraction.normalize_source_url("https://DOCS.example.com/path#section") == ("https://docs.example.com/path", "docs.example.com")

@pytest.mark.parametrize("url", ["http://example.com","https://user:pass@example.com","https://example.com:444","https://example.com:","https://[2001:db8::1/path"])
def test_reject_unsafe_source_url(url):
    with pytest.raises(extraction.CandidateExtractionError):
        extraction.normalize_source_url(url)

def test_candidate_requires_specific_compute_and_offer_evidence():
    generic=Document("https://example.com/free","Free cloud services","This page describes free cloud services and general features. "*4)
    assert extraction.candidate_record(generic,"free cloud") is None
    specific=Document("https://docs.example.com/free-vm#plans","Always Free cloud virtual machines",
        "Always Free cloud virtual machines include two compute instances with monthly usage quotas. "*2)
    result=extraction.candidate_record(specific,"free cloud vm")
    assert result is not None and result["source_url"]=="https://docs.example.com/free-vm"
    assert result["provider_domain"]=="docs.example.com"
    assert "specific_compute_offer_pattern_matched" in json.loads(result["resource_signals_json"])


def test_provider_domain_and_source_ranking_are_display_only_and_boundary_safe():
    assert extraction.is_recognized_provider_domain("docs.oracle.com")
    assert extraction.is_recognized_provider_domain("www.oracle.com")
    assert not extraction.is_recognized_provider_domain("oracle.com.attacker.example")
    assert extraction.candidate_source_rank({"source_url":"https://docs.oracle.com/free-tier","title":"Free Tier"}) == 0
    assert extraction.candidate_source_classification({"source_url":"https://snapdeploy.dev/blog/free-cloud","title":"Free Cloud Hosting"}) == "likely_intermediary_article"
    assert extraction.candidate_source_rank({"source_url":"https://snapdeploy.dev/blog/free-cloud","title":"Free Cloud Hosting"}) == 3
