from __future__ import annotations

from app.modules.task_runtime.database import connection as task_runtime_connection

import hashlib
import json
import sqlite3
from datetime import datetime

import pytest

from app import cloud_resources, db, task_manager, web_sources
from app.cloud_resources import CloudResourceError
from app.task_worker import TaskContext, TaskInterrupted
from app.schema_migrations import MigrationRunner
from app.schema_registry import CLOUD_RESOURCE_MIGRATIONS, initialize_database_file


def _configure_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(tmp_path / "cloud_quota.db"))
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setattr(
        db.defaults, "cloud_resources_db_path", str(tmp_path / "cloud_resources.db")
    )
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "cloud_resources.db"))
    db.init_databases()
    task_manager.initialize_task_store()
    cloud_resources.initialize_store()


def _document(url="https://compute.example.org/free-tier", title="Free GPU compute", text=None):
    return web_sources.SourceDocument(
        url=url,
        title=title,
        text=text or (
            "Free tier GPU compute credits and quota limits. Read the official terms "
            "and usage policy before choosing a provider. " * 4
        ),
    )


def test_discovery_persists_per_provider_search_diagnostics(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    sensitive_detail = "https://private.invalid/search?token=do-not-persist"
    diagnostics = [
        {
            "provider": "Google",
            "attempts": [{
                "variant": "primary",
                "parsed_result_count": 3,
                "accepted_result_count": 3,
                "unique_result_count": 2,
                "duplicate_result_count": 1,
                "error": None,
            }],
            "parsed_result_count": 3,
            "accepted_result_count": 3,
            "unique_result_count": 2,
            "duplicate_result_count": 1,
        },
        {
            "provider": "Google",
            "attempts": [{
                "variant": sensitive_detail,
                "endpoint_variant": sensitive_detail,
                "error": sensitive_detail,
            }],
        },
    ]
    documents = web_sources.SourceDocumentList(
        [document], search_provider_diagnostics=diagnostics
    )
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: documents
    )

    report = cloud_resources.discover_resources()
    latest = cloud_resources.latest_discovery_run()

    assert report["status"] == "completed"
    assert latest["query_results"][0]["provider_diagnostics"] == [
        diagnostics[0],
        {
            "provider": "Google",
            "attempts": [{
                "variant": "unknown",
                "endpoint_variant": "unknown",
                "error": "other_error",
            }],
        },
    ]
    assert sensitive_detail not in str(latest["query_results"])


def test_discovery_scope_is_broader_but_has_explicit_bounds():
    assert len(cloud_resources.DISCOVERY_QUERIES) == 5
    assert any("cloud hosting" in query for query in cloud_resources.DISCOVERY_QUERIES)
    assert cloud_resources.MAX_RESULTS_PER_QUERY == 5
    assert cloud_resources.MAX_CANDIDATES_PER_RUN == (
        len(cloud_resources.DISCOVERY_QUERIES)
        * cloud_resources.MAX_RESULTS_PER_QUERY
    )


def test_free_service_catalog_without_a_concrete_compute_offer_is_rejected():
    document = web_sources.SourceDocument(
        url="https://azure.microsoft.com/en-us/pricing/free-services/",
        title="Explore Free Azure Services",
        text=(
            "These services are free up to the specified monthly amounts.\n"
            "Linux virtual machines are available in Azure.\n"
            "Get access to free developer tools and a USD 100 credit.\n"
            "What is a container? See the terms of use."
        ) * 4,
    )

    signals = cloud_resources._resource_signals(document.title, document.text)

    assert "vm_or_container_mentioned" in signals
    assert "free_tier_or_credits_mentioned" in signals
    assert "specific_compute_offer_pattern_matched" not in signals
    assert cloud_resources._candidate_record(document, "free Azure services") is None


def test_generic_free_compute_services_title_is_not_specific_offer_evidence():
    document = web_sources.SourceDocument(
        url="https://aws.amazon.com/free/compute/",
        title="Free Compute Services on AWS",
        text=(
            "AWS Free Tier Overview\n"
            "More Compute Solutions for Free on AWS\n"
            "Instances, containers, and serverless computing for Free on AWS\n"
            "Compute is used to reference processing power, memory, networking, "
            "storage, and other resources required for computational success."
        ),
    )

    signals = cloud_resources._resource_signals(document.title, document.text)

    assert "specific_compute_offer_pattern_matched" not in signals
    assert cloud_resources._candidate_record(document, "free cloud compute") is None


def test_candidate_evidence_excerpt_prefers_matching_offer_block():
    document = web_sources.SourceDocument(
        url="https://hosting.example.org/free-cloud",
        title="Free Cloud Hosting Plan",
        text=(
            "Skip to main content\n"
            "Documentation Pricing Account Menu\n"
            "Free cloud services overview\n"
            "Our free cloud hosting plan provides a Linux cloud server with 2 vCPU.\n"
            "The free plan has monthly usage quotas and runtime limits.\n"
            "Read our service terms for restrictions."
        ) * 3,
    )

    candidate = cloud_resources._candidate_record(document, "free cloud hosting")

    assert candidate is not None
    assert "Our free cloud hosting plan provides" in candidate["evidence_excerpt"]
    assert "Skip to main content" not in candidate["evidence_excerpt"]


def test_official_always_free_compute_document_is_still_a_candidate():
    document = web_sources.SourceDocument(
        url="https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm",
        title="Always Free Resources",
        text=(
            "All tenancies get a set of Always Free resources in the Compute service "
            "for creating compute virtual machine instances.\n"
            "All tenancies get the first 1,500 OCPU hours and 9,000 GB hours per month "
            "for free for VM instances using the VM.Standard.A1.Flex shape."
        ) * 3,
    )

    assert cloud_resources._candidate_record(document, "official always free virtual machine") is not None


def test_legacy_free_service_catalog_is_hidden_after_contextual_recheck(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()

    legacy_title = "Explore Free Azure Services"
    legacy_text = (
        "These services are free up to the specified monthly amounts. "
        "Linux virtual machines are available in Azure. "
        "Get access to free developer tools and a USD 100 credit. "
        "What is a container? See the terms of use. "
    ) * 4
    legacy_signals = [
        "free_tier_or_credits_mentioned",
        "vm_or_container_mentioned",
        "terms_or_policy_mentioned",
        "specific_compute_offer_pattern_matched",
    ]
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET source_url=?, provider_domain=?, title=?,
                   evidence_excerpt=?, resource_signals_json=?
               WHERE source_url=?""",
            (
                "https://azure.microsoft.com/en-us/pricing/free-services/",
                "azure.microsoft.com",
                legacy_title,
                legacy_text,
                json.dumps(legacy_signals),
                document.url,
            ),
        )
        connection.commit()

    assert cloud_resources.list_candidates() == []


def test_free_cloud_hosting_offer_is_accepted_as_a_compute_candidate():
    document = web_sources.SourceDocument(
        url="https://hosting.example.org/free-cloud",
        title="Free Cloud Hosting Plan",
        text=(
            "Our free cloud hosting plan provides a Linux cloud server with 2 vCPU. "
            "The free plan has monthly usage quotas and runtime limits. "
            "See the service terms for restrictions. "
        ) * 5,
    )

    candidate = cloud_resources._candidate_record(document, "free cloud hosting")

    assert candidate is not None
    assert "cloud_hosting_mentioned" in json.loads(candidate["resource_signals_json"])
    assert "specific_compute_offer_pattern_matched" in json.loads(
        candidate["resource_signals_json"]
    )


def test_cloud_resource_store_uses_its_own_versioned_database(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)

    assert db.defaults.cloud_resources_db_path != db.defaults.learning_db_path
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {
            "module_schema_migrations",
            "cloud_resource_candidates",
            "cloud_resource_discovery_runs",
            "cloud_resource_claims",
            "cloud_resource_selection_plans",
            "cloud_resource_selection_decisions",
        } <= tables
        assert not {
            "provider_access_consents",
            "provider_access_consent_events",
            "provider_quota_snapshots",
            "oci_limit_access_consents",
            "oci_limit_consent_events",
            "oci_limit_snapshots",
        } & tables
        assert connection.execute(
            "SELECT MAX(version) FROM module_schema_migrations"
        ).fetchone()[0] == 10
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_provider_consent_and_quota_rows_move_to_cloud_quota_database(tmp_path, monkeypatch):
    from app.modules.cloud_quota import database as quota_database

    cloud_path = tmp_path / "legacy-cloud-resources.db"
    quota_path = tmp_path / "cloud-quota.sqlite3"
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(quota_path))
    with sqlite3.connect(cloud_path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        assert MigrationRunner(CLOUD_RESOURCE_MIGRATIONS[:-2]).apply(connection) == 8
        connection.execute(
            """INSERT INTO provider_access_consents(
                provider_id,enabled,user_consent,executable_path,consent_version,consented_at
            ) VALUES ('kaggle',1,1,'/usr/bin/kaggle','kaggle-quota-readonly-v1','2026-11-30T07:00:00+00:00')"""
        )
        connection.execute(
            """INSERT INTO provider_access_consent_events(
                provider_id,event_type,consent_version
            ) VALUES ('kaggle','consent_granted','kaggle-quota-readonly-v1')"""
        )
        connection.execute(
            """INSERT INTO provider_quota_snapshots(
                provider_id,resource,used_hours,remaining_hours,total_hours,observed_at,refresh_at
            ) VALUES ('kaggle','GPU',1.0,9.0,10.0,'2026-11-30T07:00:00+00:00','2026-11-30T08:00:00+00:00')"""
        )
        connection.execute(
            """INSERT INTO oci_limit_access_consents(
                provider_id,enabled,user_consent,executable_path,config_file,profile,
                region,compartment_id,consent_version,consented_at
            ) VALUES (
                'oracle_cloud',1,1,'/usr/bin/oci','/home/test/.oci/config','DEFAULT',
                'us-ashburn-1','ocid1.compartment.oc1..exampleuniqueID',
                'oci-readonly-limits-v1','2026-11-30T07:01:00+00:00'
            )"""
        )
        connection.execute(
            """INSERT INTO oci_limit_consent_events(
                provider_id,event_type,consent_version
            ) VALUES ('oracle_cloud','consent_granted','oci-readonly-limits-v1')"""
        )
        connection.execute(
            """INSERT INTO oci_limit_snapshots(
                provider_id,resource_name,limit_value,used_value,available_value,
                scope_type,scope_value,region,observed_at
            ) VALUES (
                'oracle_cloud','core-count',4,1,3,'AD','AD-1','us-ashburn-1',
                '2026-11-30T07:01:00+00:00'
            )"""
        )

    monkeypatch.setattr(db.defaults, "cloud_resources_db_path", str(cloud_path))
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(cloud_path))
    assert cloud_resources.initialize_store() == 10
    with sqlite3.connect(cloud_path) as cloud:
        assert cloud.execute(
            "SELECT MAX(version) FROM module_schema_migrations"
        ).fetchone()[0] == 10
        names = {
            row[0] for row in cloud.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {
            "provider_access_consents","provider_access_consent_events","provider_quota_snapshots",
            "oci_limit_access_consents","oci_limit_consent_events","oci_limit_snapshots",
        } & names
    with quota_database.connection() as quota:
        assert tuple(quota.execute(
            "SELECT enabled,executable_path FROM provider_access_consents WHERE provider_id='kaggle'"
        ).fetchone()) == (1,"/usr/bin/kaggle")
        assert tuple(quota.execute(
            "SELECT resource,used_hours,remaining_hours FROM provider_quota_snapshots"
        ).fetchone()) == ("GPU",1.0,9.0)
        assert tuple(quota.execute(
            "SELECT enabled,region,compartment_id FROM oci_limit_access_consents WHERE provider_id='oracle_cloud'"
        ).fetchone()) == (1,"us-ashburn-1","ocid1.compartment.oc1..exampleuniqueID")
        assert tuple(quota.execute(
            "SELECT resource_name,limit_value,available_value FROM oci_limit_snapshots"
        ).fetchone()) == ("core-count",4.0,3.0)
        assert quota.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_discovery_persists_provenance_and_keeps_candidates_unreviewed(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    calls = []

    def fake_discover(query, *, limit):
        calls.append((query, limit))
        return [_document()]

    report = cloud_resources.discover_resources(discover_fn=fake_discover)

    assert report["status"] == "completed"
    assert report["queries_attempted"] == len(cloud_resources.DISCOVERY_QUERIES)
    assert report["sources_seen"] == len(cloud_resources.DISCOVERY_QUERIES)
    assert report["candidates_upserted"] == 1
    assert all(limit == cloud_resources.MAX_RESULTS_PER_QUERY for _, limit in calls)

    candidate = cloud_resources.list_candidates()[0]
    assert candidate["provider_domain"] == "compute.example.org"
    assert candidate["source_url"] == "https://compute.example.org/free-tier"
    assert len(candidate["content_sha256"]) == 64
    assert candidate["review_status"] == "unreviewed"
    assert candidate["availability_status"] == "unknown"
    assert candidate["freshness_status"] == "fresh"
    assert candidate["reviewed_content_sha256"] is None
    assert candidate["quota"] == {}
    assert "gpu_or_accelerator_mentioned" in candidate["resource_signals"]
    assert "free_tier_or_credits_mentioned" in candidate["resource_signals"]
    assert candidate["evidence_excerpt"]
    assert any(claim["claim_type"] == "free_tier_mention" for claim in candidate["observed_claims"])
    assert all(claim["review_status"] == "unreviewed" for claim in candidate["observed_claims"])
    assert candidate["eligibility_assessment"]["status"] == "blocked"
    assert candidate["eligibility_assessment"]["execution_authorized"] is False
    latest = cloud_resources.latest_discovery_run()
    assert latest["id"] == report["run_id"]
    assert latest["status"] == "completed"
    assert len(latest["query_results"]) == len(cloud_resources.DISCOVERY_QUERIES)


def test_refresh_preserves_review_only_when_source_content_is_unchanged(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    first = _document(text="Free tier GPU compute quota. Official usage terms. " * 4)
    changed = _document(text=("CPU compute credits and storage quota. Official usage terms. "
                              "2 vCPU and 16 GB RAM. " * 4))
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [first]
    )
    cloud_resources.discover_resources()
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET review_status='approved', availability_status='available',
                   quota_json=?, terms_url=?, reviewed_at=CURRENT_TIMESTAMP,
                   reviewed_content_sha256=content_sha256 WHERE source_url=?""",
            (json.dumps({"cpu": "2 vCPU"}), "https://compute.example.org/terms", first.url),
        )
        connection.commit()

    # Re-observing identical evidence must not erase an explicit review decision.
    cloud_resources.discover_resources()
    candidate = cloud_resources.list_candidates()[0]
    assert candidate["review_status"] == "approved"
    assert candidate["availability_status"] == "available"
    assert candidate["quota"] == {"cpu": "2 vCPU"}
    assert candidate["terms_url"] == "https://compute.example.org/terms"

    # A changed page invalidates review and quota claims tied to the old content hash.
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [changed]
    )
    cloud_resources.discover_resources()
    candidate = cloud_resources.list_candidates()[0]
    assert candidate["content_sha256"] == hashlib.sha256(
        f"{changed.title}\n{' '.join(changed.text.split())}".encode()
    ).hexdigest()
    assert candidate["review_status"] == "unreviewed"
    assert candidate["availability_status"] == "unknown"
    assert candidate["quota"] == {}
    assert candidate["terms_url"] is None
    assert candidate["reviewed_at"] is None
    assert candidate["reviewed_content_sha256"] is None
    assert any(claim["claim_type"] == "cpu_count" for claim in candidate["observed_claims"])
    assert any(claim["claim_type"] == "memory_capacity" for claim in candidate["observed_claims"])
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        history = connection.execute(
            "SELECT source_content_sha256, is_current FROM cloud_resource_claims WHERE candidate_id=?",
            (candidate["id"],),
        ).fetchall()
    assert any(content_hash != candidate["content_sha256"] and current == 0 for content_hash, current in history)
    assert all(content_hash == candidate["content_sha256"] and current == 1
               for content_hash, current in history if current == 1)


def test_discovery_rejects_irrelevant_search_results(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    monkeypatch.setattr(
        web_sources,
        "fetch_public_document",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            web_sources.SourceFetchError("official fallback disabled in this test")
        ),
    )
    lyric_page = web_sources.SourceDocument(
        url="https://www.lyricsfreak.com/example/song_123.html",
        title="They Don't Care About Us lyrics",
        text=(
            "Lyrics and music information for the song. The word free appears here, "
            "but this is not technical documentation about hosted infrastructure. "
        ) * 5,
    )
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [lyric_page]
    )

    report = cloud_resources.discover_resources()

    assert report["status"] == "failed"
    assert report["sources_seen"] == len(cloud_resources.DISCOVERY_QUERIES)
    assert report["candidates_upserted"] == 0
    assert "No relevant valid public HTTPS cloud-compute" in report["error_summary"]
    assert cloud_resources.list_candidates() == []
    latest = cloud_resources.latest_discovery_run()
    assert latest["query_results"][0]["candidate_filter"]["documents_checked"] == 1
    assert latest["query_results"][0]["candidate_filter"]["rejected_as_irrelevant"] == 1


@pytest.mark.parametrize(
    "url",
    [
        "https://@compute.example.org/free-cloud-server",
        "https://:secret@compute.example.org/free-cloud-server",
        "https://user:@compute.example.org/free-cloud-server",
        "https://compute.example.org:/free-cloud-server",
        "https://compute.example.org:",
        "https://compute.example.org:not-a-port/free-cloud-server",
        "https://[2001:db8::1/free-cloud-server",
    ],
)
def test_cloud_resource_source_url_rejects_invalid_authority(url):
    with pytest.raises(CloudResourceError):
        cloud_resources._normalize_source_url(url)


def test_provider_domain_recognition_uses_safe_host_boundaries():
    assert cloud_resources._is_recognized_provider_domain("docs.oracle.com")
    assert cloud_resources._is_recognized_provider_domain("www.oracle.com")
    assert not cloud_resources._is_recognized_provider_domain("shicheng-guo.github.io")
    assert not cloud_resources._is_recognized_provider_domain("oracle.com.attacker.example")


def test_candidate_source_classification_marks_likely_articles_without_claiming_verification():
    assert cloud_resources._candidate_source_classification({
        "source_url": "https://snapdeploy.dev/blog/free-cloud-deployment-platforms-2026-comparison",
        "title": "Free Cloud Hosting Platforms Compared",
    }) == "likely_intermediary_article"
    assert cloud_resources._candidate_source_classification({
        "source_url": "https://compute.example.org/pricing",
        "title": "Compute pricing",
    }) == "unclassified_unverified_domain"
    assert cloud_resources._candidate_source_classification({
        "source_url": "https://docs.oracle.com/en-us/iaas/Content/FreeTier/",
        "title": "How to use the free tier",
    }) == "recognized_provider_domain"
    assert cloud_resources._candidate_source_rank({
        "source_url": "https://compute.example.org/pricing",
        "title": "Compute pricing",
    }) < cloud_resources._candidate_source_rank({
        "source_url": "https://snapdeploy.dev/blog/free-cloud-compute-guide",
        "title": "Free cloud compute guide",
    })


def test_list_candidates_prioritizes_official_references_before_newer_articles(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    secondary_article = _document(
        url="https://agentdeals.dev/free-cloud-compute-guide",
        title="Free cloud compute guide",
    )
    official_reference = _document(
        url="https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm",
        title="Always Free Resources",
    )
    monkeypatch.setattr(
        web_sources,
        "discover_sources",
        lambda query, limit=3: [secondary_article, official_reference],
    )
    cloud_resources.discover_resources()

    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET last_seen_at=datetime('now')
               WHERE source_url=?""",
            (secondary_article.url,),
        )
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET last_seen_at=datetime('now', '-3 days')
               WHERE source_url=?""",
            (official_reference.url,),
        )
        connection.commit()

    candidates = cloud_resources.list_candidates(limit=2)

    assert [candidate["provider_domain"] for candidate in candidates] == [
        "docs.oracle.com",
        "agentdeals.dev",
    ]
    assert candidates[0]["source_authority"] == "recognized_official_domain"
    assert candidates[0]["source_classification"] == "recognized_provider_domain"
    assert candidates[1]["source_authority"] == "unverified_domain"
    assert candidates[1]["source_classification"] == "likely_intermediary_article"
    assert cloud_resources.list_candidates(limit=1)[0]["provider_domain"] == "docs.oracle.com"


def test_list_candidates_deduplicates_urls_with_tracking_and_www_variants(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()

    duplicate_url = "https://www.compute.example.org/free-tier?utm_source=duplicate#section"
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """INSERT INTO cloud_resource_candidates(
                   source_url, provider_domain, title, content_sha256,
                   resource_signals_json, evidence_excerpt, discovery_query
               )
               SELECT ?, provider_domain, title, content_sha256,
                      resource_signals_json, evidence_excerpt, discovery_query
               FROM cloud_resource_candidates WHERE source_url=?""",
            (duplicate_url, document.url),
        )
        connection.commit()

    candidates = cloud_resources.list_candidates()

    assert len(candidates) == 1
    assert candidates[0]["provider_domain"] == "compute.example.org"



def test_generic_ai_product_page_with_broad_signals_is_not_a_compute_candidate():
    chatgpt_page = web_sources.SourceDocument(
        url="https://openai.com/index/chatgpt/",
        title="Introducing ChatGPT | OpenAI",
        text=(
            "This article describes a conversational AI model. GPU systems may be used "
            "by AI providers. Some product features are free. Terms and policy pages "
            "describe usage limits and credits. " * 4
        ),
    )

    signals = cloud_resources._resource_signals(chatgpt_page.title, chatgpt_page.text)
    assert {
        "gpu_or_accelerator_mentioned",
        "free_tier_or_credits_mentioned",
        "quota_or_limit_mentioned",
        "terms_or_policy_mentioned",
    } <= set(signals)
    assert "specific_compute_offer_pattern_matched" not in signals
    assert cloud_resources._candidate_record(
        chatgpt_page, "official free cloud CPU virtual machine compute credits free tier"
    ) is None


def test_list_candidates_hides_legacy_ai_product_page_with_only_broad_signals(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()

    generic_title = "Introducing ChatGPT | OpenAI"
    generic_text = (
        "This article describes a conversational AI model. GPU systems may be used "
        "by AI providers. Some product features are free. Terms and policy pages "
        "describe usage limits and credits. " * 4
    )
    signals = cloud_resources._resource_signals(generic_title, generic_text)
    # Store a row from an older version that accepted broad word-level matches.
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET source_url=?, provider_domain=?, title=?, evidence_excerpt=?,
                   resource_signals_json=?
               WHERE source_url=?""",
            (
                "https://openai.com/index/chatgpt/",
                "openai.com",
                generic_title,
                generic_text,
                json.dumps(signals),
                document.url,
            ),
        )
        connection.commit()

    assert cloud_resources.list_candidates() == []


def test_list_candidates_hides_irrelevant_rows_saved_by_older_versions(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()

    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET title=?, evidence_excerpt=?, resource_signals_json=?
               WHERE source_url=?""",
            (
                "Michael Jackson - song lyrics",
                "Song lyrics and music information, not cloud-compute documentation.",
                json.dumps(["free_tier_or_credits_mentioned"]),
                document.url,
            ),
        )
        connection.commit()

    assert cloud_resources.list_candidates() == []


def test_discovery_falls_back_to_official_references_when_search_is_irrelevant(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    lyric_page = web_sources.SourceDocument(
        url="https://www.lyricsfreak.com/example/song_123.html",
        title="They Don't Care About Us lyrics",
        text=(
            "Lyrics and music information. The word free appears here, "
            "but this is not technical documentation about hosted infrastructure. "
        ) * 5,
    )
    official_documents = {
        url: _document(
            url=url,
            title=title,
            text=(
                "Free compute resources include GPU or CPU environments. "
                "Review the current quota limits and usage terms. "
                "Availability depends on the account and may change. "
            ) * 4,
        )
        for url, title in cloud_resources.OFFICIAL_REFERENCE_SOURCES
    }
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [lyric_page]
    )
    monkeypatch.setattr(
        web_sources,
        "fetch_public_document",
        lambda url, title_hint: official_documents[url],
    )

    report = cloud_resources.discover_resources()

    assert report["status"] == "partial"
    assert report["queries_attempted"] == len(cloud_resources.DISCOVERY_QUERIES) + 1
    assert report["candidates_upserted"] == len(cloud_resources.OFFICIAL_REFERENCE_SOURCES)
    assert "search_results_filtered_as_irrelevant" in report["error_summary"]
    assert {item["source_url"] for item in cloud_resources.list_candidates()} == set(
        official_documents
    )
    assert cloud_resources.latest_discovery_run()["query_results"][-1]["query"] == (
        "official_reference_fallback"
    )


def test_discovery_rejects_http_sources_and_records_empty_runs(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    monkeypatch.setattr(
        web_sources,
        "fetch_public_document",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            web_sources.SourceFetchError("official fallback disabled in this test")
        ),
    )
    monkeypatch.setattr(
        web_sources,
        "discover_sources",
        lambda query, limit=3: [
            _document(url="http://compute.example.org/free"),
            _document(url="https://compute.example.org/short", text="Too short"),
        ],
    )

    report = cloud_resources.discover_resources()

    assert report["status"] == "failed"
    assert report["candidates_upserted"] == 0
    assert "No relevant valid public HTTPS cloud-compute" in report["error_summary"]
    assert cloud_resources.list_candidates() == []




def test_discovery_records_safe_provider_codes_without_raw_error_messages(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    sensitive_detail = "https://private.invalid/search?token=do-not-persist"

    def fail_fallback(*_args, **_kwargs):
        raise web_sources.SourceFetchError(f"request failed for {sensitive_detail}")

    monkeypatch.setattr(web_sources, "fetch_public_document", fail_fallback)

    def failed_search(_query, *, limit):
        error = web_sources.SourceFetchError(
            f"provider request failed for {sensitive_detail}"
        )
        error.provider_diagnostics = [
            {
                "provider": "DuckDuckGo",
                "attempts": [{"error": "no_parseable_results"}],
            },
            {
                "provider": "Bing",
                "attempts": [{"error": "no_parseable_results"}],
            },
            {
                "provider": "Google",
                "attempts": [{
                    "variant": sensitive_detail,
                    "endpoint_variant": sensitive_detail,
                    "error": sensitive_detail,
                    "parsed_result_count": 1,
                }],
            },
        ]
        raise error

    monkeypatch.setattr(web_sources, "discover_sources", failed_search)

    report = cloud_resources.discover_resources()

    assert report["status"] == "failed"
    assert report["sources_seen"] == 0
    assert report["candidates_upserted"] == 0
    assert "DuckDuckGo:no_parseable_results" in report["error_summary"]
    assert "Bing:no_parseable_results" in report["error_summary"]
    assert sensitive_detail not in report["error_summary"]
    latest = cloud_resources.latest_discovery_run()
    assert "Bing:no_parseable_results" in latest["query_results"][0]["error"]
    assert sensitive_detail not in latest["query_results"][0]["error"]
    assert sensitive_detail not in str(latest["query_results"])



def test_stale_cloud_discovery_task_cannot_upsert_candidates(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    payload = {"trigger": "manual"}
    task = task_manager.create_task(
        cloud_resources.CLOUD_DISCOVERY_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "cloud-discovery-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    query_count = 0
    reclaimed = False

    def discover(_query, *, limit):
        nonlocal query_count, reclaimed
        query_count += 1
        if query_count == len(cloud_resources.DISCOVERY_QUERIES):
            with task_runtime_connection() as connection:
                connection.execute(
                    "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
                    ("2000-01-01T00:00:00.000000+00:00", task["id"]),
                )
            new_claim = task_manager.claim_next_task(worker_id)
            assert new_claim is not None and new_claim["id"] == task["id"]
            assert new_claim["lease_epoch"] > context.lease_epoch
            reclaimed = True
        return [_document()]

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        cloud_resources.discover_resources(
            discover_fn=discover,
            checkpoint=context.checkpoint,
            task_context=context,
            expected_task_type=cloud_resources.CLOUD_DISCOVERY_TASK_TYPE,
            expected_payload=payload,
        )

    with cloud_resources._connect() as connection:
        candidate_count = connection.execute(
            "SELECT COUNT(*) FROM cloud_resource_candidates"
        ).fetchone()[0]
    assert reclaimed is True
    assert candidate_count == 0
    latest = cloud_resources.latest_discovery_run()
    assert latest is not None
    assert latest["status"] == "failed"
    assert latest["error_summary"] == "discovery_abandoned:task_lease_lost"


def test_direct_discovery_interruption_settles_run_without_task_context(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)

    def interrupt(_checkpoint):
        raise TaskInterrupted("direct discovery cancelled")

    with pytest.raises(TaskInterrupted, match="direct discovery cancelled"):
        cloud_resources.discover_resources(
            discover_fn=lambda _query, *, limit: [],
            checkpoint=interrupt,
        )

    latest = cloud_resources.latest_discovery_run()
    assert latest is not None
    assert latest["status"] == "failed"
    assert latest["error_summary"] == "discovery_interrupted"


def test_daily_discovery_enqueue_is_idempotent(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)

    first = cloud_resources.ensure_daily_discovery_scheduled()
    second = cloud_resources.ensure_daily_discovery_scheduled()

    assert first["id"] == second["id"]
    assert first["task_type"] == cloud_resources.CLOUD_DISCOVERY_TASK_TYPE
    assert first["status"] == "queued"
    assert first["payload"] == {"trigger": "scheduled"}


def test_daily_discovery_recovers_a_pre_run_cancelled_task(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)

    first = cloud_resources.ensure_daily_discovery_scheduled()
    cancelled = task_manager.request_cancel(first["id"])
    assert cancelled["status"] == "cancelled"

    recovery = cloud_resources.ensure_daily_discovery_scheduled()

    assert recovery["id"] != first["id"]
    assert recovery["task_type"] == cloud_resources.CLOUD_DISCOVERY_TASK_TYPE
    assert recovery["status"] == "queued"


def test_discovery_handler_schedules_next_daily_pass(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    captured = {}
    monkeypatch.setattr(
        cloud_resources,
        "discover_resources",
        lambda checkpoint=None, task_context=None, expected_task_type=None, expected_payload=None: (
            captured.update({
                "checkpoint": checkpoint,
                "task_context": task_context,
                "task_type": expected_task_type,
                "payload": expected_payload,
            })
            or {
                "run_id": 1,
                "status": "completed",
                "queries_attempted": 3,
                "sources_seen": 2,
                "candidates_upserted": 2,
                "error_summary": None,
            }
        ),
    )

    class Context:
        def checkpoint(self, data):
            return data

        def assert_current(self, connection=None, *, expected_task_type=None, expected_payload=None):
            assert expected_task_type == cloud_resources.CLOUD_DISCOVERY_TASK_TYPE
            assert expected_payload == {"trigger": "manual"}

    result = cloud_resources.handle_discovery_task(
        {"trigger": "manual"}, None, Context()
    )
    assert captured["checkpoint"] is not None
    assert captured["task_context"] is not None
    assert captured["task_type"] == cloud_resources.CLOUD_DISCOVERY_TASK_TYPE
    assert captured["payload"] == {"trigger": "manual"}
    next_task = task_manager.get_task(result["next_scheduled_task_id"])
    assert next_task["task_type"] == cloud_resources.CLOUD_DISCOVERY_TASK_TYPE
    assert next_task["status"] == "queued"
    assert next_task["payload"] == {"trigger": "scheduled"}
    assert datetime.fromisoformat(result["next_scheduled_at"]).tzinfo is not None


def test_discovery_handler_does_not_schedule_after_lease_reclaim(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    payload = {"trigger": "manual"}
    task = task_manager.create_task(
        cloud_resources.CLOUD_DISCOVERY_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "cloud-discovery-handler-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )

    def lose_lease(**_kwargs):
        with task_runtime_connection() as connection:
            connection.execute(
                "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
                ("2000-01-01T00:00:00.000000+00:00", task["id"]),
            )
        reclaimed = task_manager.claim_next_task(worker_id)
        assert reclaimed is not None and reclaimed["lease_epoch"] > context.lease_epoch
        return {
            "run_id": 1, "status": "completed", "queries_attempted": 1,
            "sources_seen": 1, "candidates_upserted": 1, "error_summary": None,
        }

    monkeypatch.setattr(cloud_resources, "discover_resources", lose_lease)
    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        cloud_resources.handle_discovery_task(payload, None, context)

    with task_runtime_connection() as connection:
        scheduled = connection.execute(
            "SELECT COUNT(*) FROM task_queue WHERE task_type=? AND dedupe_key LIKE 'cloud-discovery:%'",
            (cloud_resources.CLOUD_DISCOVERY_TASK_TYPE,),
        ).fetchone()[0]
    assert scheduled == 0


def test_discovery_handler_keeps_daily_chain_after_cooperative_pause(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    payload = {"trigger": "manual"}
    task = task_manager.create_task(
        cloud_resources.CLOUD_DISCOVERY_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "cloud-discovery-pause-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    query_count = 0

    def discover_and_pause(_query, *, limit):
        nonlocal query_count
        query_count += 1
        if query_count == len(cloud_resources.DISCOVERY_QUERIES):
            task_manager.request_pause(task["id"])
        return [_document()]

    monkeypatch.setattr(web_sources, "discover_sources", discover_and_pause)
    with pytest.raises(TaskInterrupted):
        cloud_resources.handle_discovery_task(payload, None, context)

    saved = task_manager.get_task(task["id"])
    assert saved["status"] == "paused"
    abandoned = cloud_resources.latest_discovery_run()
    assert abandoned is not None
    assert abandoned["status"] == "failed"
    assert abandoned["error_summary"] == "discovery_abandoned:task_lease_lost"
    with task_runtime_connection() as connection:
        scheduled = connection.execute(
            "SELECT COUNT(*) FROM task_queue WHERE task_type=? AND dedupe_key LIKE 'cloud-discovery:%'",
            (cloud_resources.CLOUD_DISCOVERY_TASK_TYPE,),
        ).fetchone()[0]
    assert scheduled == 1


def test_final_run_update_pause_is_settled_after_candidate_commit(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    payload = {"trigger": "manual"}
    task = task_manager.create_task(
        cloud_resources.CLOUD_DISCOVERY_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "cloud-discovery-finalize-pause-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    original_update_run = cloud_resources._update_run

    def pause_after_candidate_commit(run_id, **kwargs):
        # This wrapper runs only at finalization, after the candidate transaction.
        assert cloud_resources.list_candidates()
        task_manager.request_pause(task["id"])
        return original_update_run(run_id, **kwargs)

    scheduled = []

    def schedule_next_daily_run(*, task_context=None, expected_task_type=None, expected_payload=None):
        scheduled.append((task_context, expected_task_type, expected_payload))

    monkeypatch.setattr(web_sources, "discover_sources", lambda _query, limit=5: [_document()])
    monkeypatch.setattr(cloud_resources, "_update_run", pause_after_candidate_commit)
    monkeypatch.setattr(cloud_resources, "_schedule_next_daily_run", schedule_next_daily_run)

    with pytest.raises(TaskInterrupted):
        cloud_resources.handle_discovery_task(payload, None, context)

    saved = task_manager.get_task(task["id"])
    assert saved["status"] == "paused"
    run = cloud_resources.latest_discovery_run()
    assert run is not None
    assert run["status"] == "failed"
    assert run["error_summary"] == "discovery_abandoned:task_lease_lost"
    assert len(scheduled) == 1


def test_discovery_handler_keeps_daily_chain_when_pause_races_with_child_insert(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    payload = {"trigger": "manual"}
    task = task_manager.create_task(
        cloud_resources.CLOUD_DISCOVERY_TASK_TYPE, payload, max_attempts=3
    )
    worker_id = "cloud-discovery-schedule-pause-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )

    def pause_before_child_insert(**_kwargs):
        task_manager.request_pause(task["id"])
        return {
            "run_id": 1, "status": "completed", "queries_attempted": 5,
            "sources_seen": 5, "candidates_upserted": 1, "error_summary": None,
        }

    monkeypatch.setattr(
        cloud_resources, "discover_resources", pause_before_child_insert
    )
    with pytest.raises(TaskInterrupted):
        cloud_resources.handle_discovery_task(payload, None, context)

    assert task_manager.get_task(task["id"])["status"] == "paused"
    with task_runtime_connection() as connection:
        scheduled = connection.execute(
            "SELECT COUNT(*) FROM task_queue WHERE task_type=? AND dedupe_key LIKE 'cloud-discovery:%'",
            (cloud_resources.CLOUD_DISCOVERY_TASK_TYPE,),
        ).fetchone()[0]
    assert scheduled == 1


def test_cloud_discovery_migrations_can_initialize_a_fresh_database():
    with sqlite3.connect(":memory:") as connection:
        from app.schema_migrations import MigrationRunner
        assert MigrationRunner(CLOUD_RESOURCE_MIGRATIONS).apply(connection) == 10
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"



def test_review_candidate_requires_current_hash_and_https_terms(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    document = _document()
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()
    candidate = cloud_resources.list_candidates()[0]

    reviewed = cloud_resources.review_candidate(
        candidate["id"],
        expected_content_sha256=candidate["content_sha256"],
        review_status="approved",
        availability_status="available",
        quota={"cpu": "2 vCPU", "hours_per_month": 100},
        terms_url="https://compute.example.org/terms",
    )
    assert reviewed["review_status"] == "approved"
    assert reviewed["availability_status"] == "available"
    assert reviewed["reviewed_content_sha256"] == candidate["content_sha256"]
    assert reviewed["reviewed_at"]
    assert reviewed["quota"] == {"cpu": "2 vCPU", "hours_per_month": 100}

    with pytest.raises(cloud_resources.CloudResourceConflictError, match="content changed"):
        cloud_resources.review_candidate(
            candidate["id"],
            expected_content_sha256="0" * 64,
            review_status="approved",
            availability_status="available",
            terms_url="http://compute.example.org/terms",
        )
    with pytest.raises(cloud_resources.CloudResourceError, match="HTTPS"):
        cloud_resources.review_candidate(
            candidate["id"],
            expected_content_sha256=candidate["content_sha256"],
            review_status="approved",
            availability_status="available",
            terms_url="http://compute.example.org/terms",
        )


def test_stale_candidate_loses_availability_and_cannot_be_reviewed(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [_document()]
    )
    cloud_resources.discover_resources()
    candidate = cloud_resources.list_candidates()[0]
    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET review_status='approved', availability_status='available',
                   reviewed_at=CURRENT_TIMESTAMP, reviewed_content_sha256=content_sha256,
                   last_seen_at=datetime('now', '-31 days')
               WHERE id=?""",
            (candidate["id"],),
        )
        connection.commit()

    assert cloud_resources.mark_stale_candidates(max_age_days=30) == 1
    stale = cloud_resources.list_candidates()[0]
    assert stale["freshness_status"] == "stale"
    assert stale["availability_status"] == "unknown"
    with pytest.raises(cloud_resources.CloudResourceConflictError, match="stale"):
        cloud_resources.review_candidate(
            stale["id"],
            expected_content_sha256=stale["content_sha256"],
            review_status="approved",
            availability_status="available",
            terms_url="https://compute.example.org/terms",
        )


def test_cloud_resource_v1_upgrade_invalidates_legacy_approval(tmp_path):
    path = tmp_path / "legacy-cloud.db"
    with sqlite3.connect(path) as connection:
        assert MigrationRunner(CLOUD_RESOURCE_MIGRATIONS[:1]).apply(connection) == 1
        connection.execute(
            """INSERT INTO cloud_resource_candidates(
                   source_url, provider_domain, title, content_sha256,
                   review_status, availability_status, quota_json, terms_url, discovery_query
               ) VALUES (?, ?, ?, ?, 'approved', 'available', ?, ?, ?)""",
            (
                "https://compute.example.org/free",
                "compute.example.org",
                "Free compute",
                "a" * 64,
                json.dumps({"cpu": "2 vCPU"}),
                "https://compute.example.org/terms",
                "free compute",
            ),
        )
        connection.commit()

    assert initialize_database_file(path, CLOUD_RESOURCE_MIGRATIONS) == 10
    with sqlite3.connect(path) as connection:
        row = connection.execute(
            """SELECT review_status, availability_status, quota_json, terms_url,
                      freshness_status, reviewed_content_sha256
               FROM cloud_resource_candidates WHERE source_url=?""",
            ("https://compute.example.org/free",),
        ).fetchone()
    assert row == ("unreviewed", "unknown", "{}", None, "fresh", None)


def test_claim_acceptance_requires_approved_source_and_exact_current_hash(
    tmp_path, monkeypatch
):
    _configure_paths(tmp_path, monkeypatch)
    document = _document(text=(
        "Free tier includes 2 vCPU and 8 GB RAM. Read terms before use. " * 4
    ))
    monkeypatch.setattr(
        web_sources, "discover_sources", lambda query, limit=3: [document]
    )
    cloud_resources.discover_resources()
    candidate = cloud_resources.list_candidates()[0]
    claim = next(
        item for item in candidate["observed_claims"]
        if item["claim_type"] == "cpu_count"
    )

    with pytest.raises(cloud_resources.CloudResourceConflictError, match="approve the candidate"):
        cloud_resources.review_claim(
            candidate["id"],
            claim["id"],
            expected_source_content_sha256=candidate["content_sha256"],
            review_status="accepted",
        )

    cloud_resources.review_candidate(
        candidate["id"],
        expected_content_sha256=candidate["content_sha256"],
        review_status="approved",
        availability_status="unknown",
        terms_url="https://compute.example.org/terms",
    )
    reviewed = cloud_resources.review_claim(
        candidate["id"],
        claim["id"],
        expected_source_content_sha256=candidate["content_sha256"],
        review_status="accepted",
    )
    assert reviewed["review_status"] == "accepted"
    assert reviewed["reviewed_at"]
    assert reviewed["source_content_sha256"] == candidate["content_sha256"]

    with pytest.raises(cloud_resources.CloudResourceConflictError, match="evidence changed"):
        cloud_resources.review_claim(
            candidate["id"],
            claim["id"],
            expected_source_content_sha256="0" * 64,
            review_status="rejected",
        )



def test_selection_plan_history_persists_only_minimal_decision_snapshot(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    plan = {
        "plan_version": "provider-neutral-selection-v1",
        "status": "candidate_found",
        "selected_candidate_id": 12,
        "execution_authorized": False,
        "remote_execution_enabled": False,
        "requirements": {
            "min_cpu_count": 2,
            "min_memory_gib": 8.0,
            "require_gpu": False,
            "gpu_models": [],
            "allowed_provider_domains": [],
        },
        "limitations": ["No remote execution."],
        "candidates": [
            {
                "candidate_id": 12,
                "provider_domain": "compute.example.org",
                "content_sha256": "a" * 64,
                "eligible_for_adapter_review": True,
                "execution_authorized": False,
                "preflight_status": "ready_for_provider_adapter",
                "capabilities": {"cpu_count": 4, "memory_gib": 16.0, "gpu_models": []},
                "reasons": [],
                "policy_blockers": [],
                "policy_review_needed": ["Provider adapter still required."],
            }
        ],
    }

    saved = cloud_resources.save_resource_selection_plan(plan)
    fetched = cloud_resources.get_resource_selection_plan(saved["plan_id"])
    listed = cloud_resources.list_resource_selection_plans(limit=10)

    assert fetched["status"] == "candidate_found"
    assert fetched["selected_candidate_id"] == 12
    assert fetched["requirements"] == plan["requirements"]
    assert fetched["candidates"][0]["content_sha256"] == "a" * 64
    assert fetched["candidates"][0]["capabilities"]["memory_gib"] == 16.0
    assert fetched["execution_authorized"] is False
    assert fetched["remote_execution_enabled"] is False
    assert listed[0]["plan_id"] == saved["plan_id"]

    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        stored = connection.execute(
            "SELECT requirements_json FROM cloud_resource_selection_plans WHERE id=?",
            (saved["plan_id"],),
        ).fetchone()[0]
        columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(cloud_resource_selection_decisions)"
            )
        }
    assert "evidence_excerpt" not in columns
    assert "private_key" not in stored


def test_selection_plan_storage_rejects_any_execution_authorization(tmp_path, monkeypatch):
    _configure_paths(tmp_path, monkeypatch)
    plan = {
        "plan_version": "provider-neutral-selection-v1",
        "status": "no_eligible_candidate",
        "selected_candidate_id": None,
        "execution_authorized": True,
        "remote_execution_enabled": False,
        "requirements": {},
        "candidates": [],
    }

    with pytest.raises(CloudResourceError, match="cannot authorize"):
        cloud_resources.save_resource_selection_plan(plan)

    with sqlite3.connect(db.defaults.cloud_resources_db_path) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM cloud_resource_selection_plans"
        ).fetchone()[0]
    assert count == 0
