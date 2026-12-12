from __future__ import annotations

from cloud_resources import CloudResourcesService, database, schema


def test_portable_service_uses_private_repository_and_injected_scheduler(tmp_path, monkeypatch):
    database_path = tmp_path / "cloud-resources-service.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(database_path))
    database.initialize_store(schema.MIGRATIONS)
    scheduled = []
    service = CloudResourcesService(
        enqueue_discovery_task=lambda *, manual: scheduled.append(manual) or {
            "task_id": 17, "manual": manual
        }
    )

    queued = service.enqueue_discovery_task(manual=True)
    assert queued == {"task_id": 17, "manual": True}
    assert scheduled == [True]

    candidate = service.add_manual_candidate(
        source_url="https://docs.example.com/free-vm",
        title="Always Free cloud virtual machines",
        description=(
            "Always Free cloud virtual machines include two compute instances "
            "with monthly usage quotas and published service terms. "
        ) * 2,
    )
    assert candidate["review_status"] == "unreviewed"
    assert service.list_candidates(limit=5)[0]["id"] == candidate["id"]

    plan = {
        "plan_version": "provider-neutral-selection-v1",
        "status": "no_eligible_candidate",
        "requirements": {},
        "limitations": [],
        "candidates": [],
        "selected_candidate_id": None,
        "execution_authorized": False,
        "remote_execution_enabled": False,
    }
    saved = service.save_resource_selection_plan(plan)
    assert service.get_resource_selection_plan(saved["plan_id"])["status"] == (
        "no_eligible_candidate"
    )
    assert service.list_resource_selection_plans(limit=1)[0]["plan_id"] == (
        saved["plan_id"]
    )

    deleted = service.delete_candidate(candidate["id"])
    assert deleted["id"] == candidate["id"]
    assert database_path.is_file()


def test_portable_service_rejects_non_boolean_scheduler_flag():
    service = CloudResourcesService(enqueue_discovery_task=lambda **kwargs: {})
    try:
        service.enqueue_discovery_task(manual=1)
    except ValueError as exc:
        assert "boolean" in str(exc)
    else:
        raise AssertionError("non-boolean manual flag must be rejected")
