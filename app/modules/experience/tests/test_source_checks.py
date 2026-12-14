from __future__ import annotations

from types import SimpleNamespace

import pytest

from experience import service, source_checks


def _experience(tmp_path, monkeypatch, urls=None):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = service.create_experience(
        "Independent source checks",
        "A technical source needs repeatable revalidation.",
        "The evidence remains stable when its source is unchanged.",
    )
    service.update_experience(
        item["id"],
        source_evidence=[
            {"url": url, "claim": "Saved technical evidence"}
            for url in (urls or ["https://docs.example.org/guide"])
        ],
        test_plan=[{
            "test": "Verify source stability",
            "expected": "The fingerprint remains identical",
            "falsifies_hypothesis": "The source fingerprint changes",
            "source_focus": "Official page",
        }],
    )
    return service.get_experience(item["id"])


def test_source_checks_persist_baseline_unchanged_and_changed(tmp_path, monkeypatch):
    item = _experience(tmp_path, monkeypatch)
    body = {"text": "A technical page body " * 8}
    monkeypatch.setattr(
        source_checks.http_clients.research,
        "fetch_public_document",
        lambda url, hint, **kw: SimpleNamespace(title="Guide", text=body["text"]),
    )
    first = source_checks.refresh_experience_sources(item["id"])
    second = source_checks.refresh_experience_sources(item["id"])
    body["text"] = "Changed technical page body " * 8
    third = source_checks.refresh_experience_sources(item["id"])
    assert [
        first["checks"][0]["outcome"],
        second["checks"][0]["outcome"],
        third["checks"][0]["outcome"],
    ] == ["baseline", "unchanged", "changed"]
    assert third["checks"][0]["previous_content_sha256"] == second["checks"][0]["content_sha256"]
    assert len(source_checks.list_source_checks(item["id"])) == 3
    assert third["verified"] is False and third["experience_mutated"] is False
    from experience.database import connection
    with connection() as conn:
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert "experience_source_checks" in tables
        assert "learning_experience_source_checks" not in tables
        assert conn.execute("PRAGMA foreign_key_list(experience_source_checks)").fetchall() == []


def test_source_checks_block_rejected_urls_without_fetching(tmp_path, monkeypatch):
    item = _experience(tmp_path, monkeypatch, ["https://127.0.0.1/private"])
    result = source_checks.refresh_experience_sources(item["id"])
    assert result["checks"][0]["outcome"] == "blocked"


def test_source_checks_are_bounded_to_three_sources(tmp_path, monkeypatch):
    urls = [f"https://docs.example.org/{index}" for index in range(5)]
    item = _experience(tmp_path, monkeypatch, urls)
    calls = []
    monkeypatch.setattr(
        source_checks.http_clients.research,
        "fetch_public_document",
        lambda url, hint, **kw: (
            calls.append(url) or SimpleNamespace(title="Guide", text="Technical body " * 8)
        ),
    )
    result = source_checks.refresh_experience_sources(item["id"])
    assert len(calls) == 3
    assert len(result["checks"]) == 3


def test_source_checks_fail_soft_when_research_is_unavailable(tmp_path, monkeypatch):
    item = _experience(tmp_path, monkeypatch)

    def unavailable(*_args, **_kwargs):
        raise source_checks.http_clients.ResearchUnavailable("Research unavailable")

    monkeypatch.setattr(source_checks.http_clients.research, "fetch_public_document", unavailable)
    result = source_checks.refresh_experience_sources(item["id"])
    assert result["checks"][0]["outcome"] == "unavailable"
    assert result["experience_mutated"] is False
    assert result["verified"] is False


def test_source_checks_reject_invalid_identifiers(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    with pytest.raises(ValueError):
        source_checks.list_source_checks(True)
