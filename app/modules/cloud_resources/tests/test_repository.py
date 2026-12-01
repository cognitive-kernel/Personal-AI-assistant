import hashlib
import json

import pytest

from app.modules.cloud_resources import database, repository, schema
from app.modules.cloud_resources.errors import CloudResourceConflictError


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "cloud.sqlite3"))
    database.initialize_store(schema.MIGRATIONS)
    return tmp_path / "cloud.sqlite3"


def _candidate(content_hash=None):
    digest = content_hash or hashlib.sha256(b"evidence").hexdigest()
    with database.connection() as connection:
        cursor = connection.execute(
            """INSERT INTO cloud_resource_candidates(
                   source_url, provider_domain, title, content_sha256,
                   resource_signals_json, evidence_excerpt, discovery_query
               ) VALUES(?,?,?,?,?,?,?)""",
            (
                "https://example.org/free-compute",
                "example.org",
                "Free cloud compute",
                digest,
                json.dumps(["specific_compute_offer_pattern_matched", "cpu_compute_mentioned"]),
                "Free cloud compute instance and monthly quota.",
                "free compute",
            ),
        )
        return int(cursor.lastrowid), digest


def test_candidate_review_persistence_is_module_owned_and_hash_bound(store):
    candidate_id, digest = _candidate()
    reviewed = repository.review_candidate(
        candidate_id,
        expected_content_sha256=digest,
        review_status="approved",
        availability_status="unknown",
        terms_url="https://example.org/terms",
    )
    assert reviewed["review_status"] == "approved"
    assert reviewed["terms_url"] == "https://example.org/terms"
    with database.connection() as connection:
        assert connection.execute(
            "SELECT review_status FROM cloud_resource_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()["review_status"] == "approved"


def test_candidate_review_rejects_stale_content(store):
    candidate_id, _ = _candidate()
    with pytest.raises(CloudResourceConflictError):
        repository.review_candidate(
            candidate_id,
            expected_content_sha256="0" * 64,
            review_status="approved",
            terms_url="https://example.org/terms",
        )


def test_claim_review_requires_approved_source_and_exact_current_hash(store):
    candidate_id, digest = _candidate()
    with database.connection() as connection:
        cursor = connection.execute(
            """INSERT INTO cloud_resource_claims(
                   candidate_id, source_content_sha256, claim_type, value_json,
                   evidence_quote, adapter_id
               ) VALUES(?,?,?,?,?,?)""",
            (candidate_id, digest, "monthly_quota", json.dumps(100), "100 hours monthly", "test"),
        )
        claim_id = int(cursor.lastrowid)
    with pytest.raises(CloudResourceConflictError):
        repository.review_claim(
            candidate_id, claim_id,
            expected_source_content_sha256=digest,
            review_status="accepted",
        )
    repository.review_candidate(
        candidate_id,
        expected_content_sha256=digest,
        review_status="approved",
        terms_url="https://example.org/terms",
    )
    claim = repository.review_claim(
        candidate_id, claim_id,
        expected_source_content_sha256=digest,
        review_status="accepted",
    )
    assert claim["review_status"] == "accepted"
    assert claim["value"] == 100
