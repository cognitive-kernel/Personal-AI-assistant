from __future__ import annotations

import pytest

from app.modules.self_improvement import database, repository


def _patch() -> str:
    return (
        "diff --git a/app/example.py b/app/example.py\n"
        "--- a/app/example.py\n"
        "+++ b/app/example.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n"
    )


def test_repository_owns_proposal_lifecycle_and_events(tmp_path, monkeypatch):
    path = tmp_path / "private.sqlite3"
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(path))
    proposal = repository.create_proposal(
        title="Example",
        rationale="Test module-owned persistence",
        patch=_patch(),
        base_commit_sha="a" * 40,
    )
    assert proposal["status"] == "proposed"
    assert proposal["patch"].endswith("+new\n")
    assert repository.list_proposals()[0]["id"] == proposal["id"]

    validated = repository.transition_proposal(
        proposal["id"],
        expected_statuses=("proposed",),
        values={
            "status": "validated",
            "validation_report_json": '{"apply_check":"passed"}',
            "validated_at": "2026-12-01T00:00:00Z",
            "updated_at": "2026-12-01T00:00:00Z",
        },
        event_type="validated",
        details={"apply_check": "passed"},
    )
    assert validated["status"] == "validated"
    assert [event["event_type"] for event in repository.proposal_events(proposal["id"])] == [
        "proposed", "validated"
    ]
    assert path.is_file()


def test_repository_transition_is_compare_and_swap(tmp_path, monkeypatch):
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(tmp_path / "private.sqlite3"))
    proposal = repository.create_proposal(
        title="Example", rationale="CAS", patch=_patch(), base_commit_sha="b" * 40
    )
    with pytest.raises(repository.ProposalRepositoryError):
        repository.transition_proposal(
            proposal["id"],
            expected_statuses=("validated",),
            values={"status": "rejected", "updated_at": "2026-12-01T00:00:00Z"},
            event_type="rejected",
            details={"reason": "stale state"},
        )
    assert repository.get_proposal(proposal["id"])["status"] == "proposed"
    assert len(repository.proposal_events(proposal["id"])) == 1


def test_repository_rejects_unapproved_update_columns(tmp_path, monkeypatch):
    monkeypatch.setenv("SELF_IMPROVEMENT_DB_PATH", str(tmp_path / "private.sqlite3"))
    proposal = repository.create_proposal(
        title="Example", rationale="Column allowlist", patch=_patch(), base_commit_sha="c" * 40
    )
    with pytest.raises(ValueError):
        repository.transition_proposal(
            proposal["id"],
            expected_statuses=("proposed",),
            values={"patch_text": "tampered"},
            event_type="validated",
            details={},
        )
