"""Host-independent extraction of specific public cloud-compute offers."""
from __future__ import annotations
import hashlib
import json
import re
from typing import Any
from urllib.parse import urlparse, urlunparse

MAX_EVIDENCE_EXCERPT = 600
MAX_SOURCE_URL_CHARS = 2048
MAX_SOURCE_TEXT_CHARS = 12000
SPECIFIC_COMPUTE_SERVICE_PATTERNS = (
    r"\b(?:cloud|hosted)\s+(?:jupyter\s+)?notebooks?\b",
    r"\bcloud\s+hosting\b", r"\bcloud\s+servers?\b",
    r"\b(?:cloud\s+vps|virtual private servers?)\b",
    r"\b(?:compute|cloud)\s+(?:virtual )?machines?\b",
    r"\b(?:virtual machines?|vm instances?|compute instances?|codespaces?|container runtimes?|developer sandboxes?)\b",
    r"\b(?:gpu|tpu|cpu)\s+(?:compute|resources?|instances?|hours?|credits?|quotas?|runtime|access)\b",
    r"\bcompute\s+(?:resources?|instances?|hours?|credits?|quotas?|runtime)\b", r"\b(?:ocpu|vcpu)\b",
)
SPECIFIC_COMPUTE_OFFER_PATTERNS = (
    r"\balways\s+free\b", r"\bfree\s+tier\b", r"\bfree\s+of\s+charge\b",
    r"\bfree\s+(?:compute|gpu|tpu|cpu|credits?|resources?|runtime|notebooks?)\b",
    r"\bfree\s+(?:cloud\s+)?hosting\b", r"\bfree\s+(?:plan|account|instance|vm|server|container)\b",
    r"\bmonthly\s+(?:usage\s+)?quotas?\b", r"\busage\s+quotas?\s+included\b",
    r"\b(?:runtime|compute)\s+limits?\b", r"\b(?:compute|gpu|tpu)\s+hours?\s+per\s+month\b",
    r"\bcredits?\s+per\s+month\b", r"\btrial\s+credits?\b",
)
COMPUTE_EVIDENCE_SIGNALS = frozenset({
    "gpu_or_accelerator_mentioned", "cpu_compute_mentioned", "notebook_environment_mentioned",
    "vm_or_container_mentioned", "cloud_hosting_mentioned",
})
OFFER_EVIDENCE_SIGNALS = frozenset({
    "free_tier_or_credits_mentioned", "quota_or_limit_mentioned", "terms_or_policy_mentioned",
})

class CandidateExtractionError(ValueError):
    """Raised when a discovered source URL cannot be safely normalized."""

def normalize_source_url(url: str) -> tuple[str, str]:
    if not isinstance(url, str) or len(url) > MAX_SOURCE_URL_CHARS:
        raise CandidateExtractionError("Discovered source URL is invalid.")
    try:
        parsed = urlparse(url)
        hostname, port = parsed.hostname, parsed.port
    except ValueError as exc:
        raise CandidateExtractionError("Cloud resource source URL has an invalid authority or port.") from exc
    if (parsed.scheme != "https" or not hostname or parsed.username is not None or parsed.password is not None
        or parsed.netloc.endswith(":") or port not in {None, 443}):
        raise CandidateExtractionError("Cloud resource sources must use public HTTPS URLs.")
    hostname = hostname.rstrip(".").lower()
    authority_host = f"[{hostname}]" if ":" in hostname else hostname
    # Rebuild the authority from the validated hostname so URL identity is
    # case-normalized and the default HTTPS port is not duplicated.
    return urlunparse(parsed._replace(netloc=authority_host, fragment="")), hostname

def segment_matches_specific_compute_offer(segment: str) -> bool:
    return bool(
        any(re.search(p, segment, flags=re.IGNORECASE) for p in SPECIFIC_COMPUTE_SERVICE_PATTERNS)
        and any(re.search(p, segment, flags=re.IGNORECASE) for p in SPECIFIC_COMPUTE_OFFER_PATTERNS)
    )

def specific_compute_offer_segments(text: str) -> list[str]:
    segments = re.split(r"[\r\n]+|(?<=[.!?;])\s+", text)
    return [" ".join(s.split()) for s in segments if s.strip() and segment_matches_specific_compute_offer(s)]

def has_specific_compute_offer_evidence(title: str, text: str) -> bool:
    return segment_matches_specific_compute_offer(" ".join(title.split())) or bool(specific_compute_offer_segments(text))

def resource_signals(title: str, text: str) -> list[str]:
    searchable = f"{title} {text}".casefold()
    rules = {
        "gpu_or_accelerator_mentioned": ("gpu", "cuda", "tpu", "accelerator"),
        "cpu_compute_mentioned": ("cpu", "vcpu", "compute"),
        "free_tier_or_credits_mentioned": ("free tier", "free", "credits", "trial"),
        "quota_or_limit_mentioned": ("quota", "limit", "usage cap", "rate limit"),
        "terms_or_policy_mentioned": ("terms", "acceptable use", "policy", "conditions"),
        "notebook_environment_mentioned": ("notebook", "jupyter", "colab"),
        "vm_or_container_mentioned": ("virtual machine", " vm ", "container", "sandbox"),
        "cloud_hosting_mentioned": ("cloud hosting", "cloud server", "cloud vps", "virtual private server", "container hosting"),
        "storage_mentioned": ("storage", "disk", "persistent volume"),
    }
    padded = f" {searchable} "
    signals = {k for k, phrases in rules.items() if any(p in padded for p in phrases)}
    if has_specific_compute_offer_evidence(title, text):
        signals.add("specific_compute_offer_pattern_matched")
    return sorted(signals)

def has_cloud_compute_relevance(signals: Any) -> bool:
    if not isinstance(signals, (list, tuple, set)):
        return False
    observed = set(signals)
    return bool("specific_compute_offer_pattern_matched" in observed
        and observed.intersection(COMPUTE_EVIDENCE_SIGNALS)
        and observed.intersection(OFFER_EVIDENCE_SIGNALS))

def candidate_record(document: Any, query: str) -> dict[str, Any] | None:
    try:
        url, domain = normalize_source_url(document.url)
    except (CandidateExtractionError, ValueError):
        return None
    title = " ".join(str(document.title).split())[:300]
    raw_text = str(document.text)[:MAX_SOURCE_TEXT_CHARS]
    normalized_text = " ".join(raw_text.split())
    if not title or len(normalized_text) < 80:
        return None
    signals = resource_signals(title, raw_text)
    if not has_cloud_compute_relevance(signals):
        return None
    evidence = specific_compute_offer_segments(raw_text)
    if evidence:
        excerpt = "\n".join(evidence)[:MAX_EVIDENCE_EXCERPT]
    elif segment_matches_specific_compute_offer(title):
        excerpt = (f"Title-only relevance match: {title}\nPage text follows:\n" + normalized_text)[:MAX_EVIDENCE_EXCERPT]
    else:
        excerpt = normalized_text[:MAX_EVIDENCE_EXCERPT]
    return {
        "source_url": url, "provider_domain": domain, "title": title,
        "content_sha256": hashlib.sha256(f"{title}\n{normalized_text}".encode("utf-8")).hexdigest(),
        "resource_signals_json": json.dumps(signals, ensure_ascii=False, separators=(",", ":")),
        "evidence_excerpt": excerpt, "normalized_text": normalized_text,
        "discovery_query": query[:300],
    }


RECOGNIZED_PROVIDER_DOMAIN_ROOTS = (
    "aws.amazon.com", "azure.microsoft.com", "learn.microsoft.com", "cloud.google.com",
    "research.google.com", "oracle.com", "docs.oracle.com", "cloud.oracle.com",
    "docs.github.com", "developer.nvidia.com", "docs.nvidia.com", "modal.com", "runpod.io",
    "nebius.com", "paperspace.com", "lambda.ai", "digitalocean.com", "developers.cloudflare.com",
    "cloudflare.com", "cloud.ibm.com", "docs.vultr.com", "vultr.com", "linode.com",
    "docs.hetzner.com", "hetzner.com", "ovhcloud.com", "alibabacloud.com",
)
OFFICIAL_REFERENCE_PATH_MARKERS = (
    "/docs/", "/documentation", "/pricing", "/billing", "/terms", "/policy",
    "/policies", "/faq", "/free/", "/free-", "/free_", "freetier", "free-tier",
    "/quota", "/usage",
)
INTERMEDIARY_PATH_MARKERS = (
    "/blog", "/article", "/tutorial", "/guide", "/comparison",
    "/compare", "/buyingguides", "/posts", "/news",
)
INTERMEDIARY_TITLE_PATTERNS = (
    r"\bhow\s+to\b", r"\bguide\b", r"\btutorial\b", r"\bcompar(?:e|ison|ing)\b",
    r"\bvs\.?\b", r"\bbest\s+\d+\b", r"\btop\s+\d+\b",
    r"\bplatforms?\s+compared\b", r"\breview\b",
)

def is_recognized_provider_domain(domain: Any) -> bool:
    """Display-only provider-domain heuristic; it does not verify a source."""
    if not isinstance(domain, str) or not domain.strip():
        return False
    host = domain.rstrip(".").lower()
    return any(host == root or host.endswith("." + root) for root in RECOGNIZED_PROVIDER_DOMAIN_ROOTS)

def candidate_source_classification(item: dict[str, Any]) -> str:
    """Classify source shape conservatively for display and ordering only."""
    parsed = urlparse(str(item.get("source_url") or ""))
    if is_recognized_provider_domain(parsed.hostname):
        return "recognized_provider_domain"
    path, title = parsed.path.casefold(), str(item.get("title") or "").casefold()
    if (any(marker in path for marker in INTERMEDIARY_PATH_MARKERS)
        or any(re.search(pattern, title, flags=re.IGNORECASE) for pattern in INTERMEDIARY_TITLE_PATTERNS)):
        return "likely_intermediary_article"
    return "unclassified_unverified_domain"

def candidate_source_rank(item: dict[str, Any]) -> int:
    """Prefer official references, recognized domains, unknown pages, then likely articles."""
    parsed = urlparse(str(item.get("source_url") or ""))
    if is_recognized_provider_domain(parsed.hostname):
        if any(marker in parsed.path.casefold() for marker in OFFICIAL_REFERENCE_PATH_MARKERS):
            return 0
        return 1
    return 3 if candidate_source_classification(item) == "likely_intermediary_article" else 2
