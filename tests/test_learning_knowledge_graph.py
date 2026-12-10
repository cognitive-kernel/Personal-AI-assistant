
from app.modules.task_runtime.database import connection as task_runtime_connection
import hashlib
import json
from types import SimpleNamespace

import pytest

from app import db, learning, learning_knowledge_graph_tasks, task_manager
from app.modules.learning.application import knowledge_graph as learning_knowledge_graph
from app.modules.learning.infrastructure.database import connection as learning_module_connection
from app.task_worker import TaskContext, TaskInterrupted


@pytest.fixture
def graph_store(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    ids = []
    entries = [
        ("Cache invalidation", "Retained knowledge about cache invalidation and stale reads."),
        ("Transaction visibility", "Retained knowledge about transaction visibility and committed writes."),
    ]
    jobs = [learning.create_job(topic) for topic, _body in entries]
    with learning_module_connection() as connection:
        for (topic, body), job in zip(entries, jobs, strict=True):
            ids.append(int(connection.execute(
                """INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id)
                   VALUES (?, ?, ?, 1, 'retained_after_review', ?)""",
                (topic, body, "web_retrieved", job["id"]),
            ).lastrowid))
    return ids


@pytest.mark.parametrize(
    "source_url",
    [
        "https://@docs.example.test/cache",
        "https://:secret@docs.example.test/cache",
        "https://user:@docs.example.test/cache",
        "https://docs.example.test:/cache",
        "https://docs.example.test:8443/cache",
        "https://docs.example.test:not-a-port/cache",
        "https://[2001:db8::1/cache",
    ],
)
def test_graph_edge_proposal_rejects_invalid_source_authority(graph_store, source_url):
    source_id, target_id = graph_store
    with pytest.raises(ValueError, match="credential-free HTTPS"):
        learning_knowledge_graph.propose_edge(
            source_id,
            target_id,
            relation_type="supports",
            source_url=source_url,
            source_excerpt="The source excerpt is long enough to pass the content bound.",
        )
    with learning_module_connection() as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM learning_knowledge_graph_edges"
        ).fetchone()[0]
    assert count == 0


def test_graph_edge_proposal_requires_retained_knowledge(graph_store):
    source_id, target_id = graph_store
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="causes",
        source_url="https://docs.example.test/cache",
        source_excerpt="The source directly describes how stale cache entries can result after writes.",
    )
    assert edge["status"] == "proposed"
    assert edge["source_sha256"] == hashlib.sha256(
        b"The source directly describes how stale cache entries can result after writes."
    ).hexdigest()


def test_stale_graph_task_cannot_store_review_result(graph_store):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="causes",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    payload = {"edge_id": edge["id"], "source_sha256": edge["source_sha256"]}
    task = task_manager.create_task(
        learning_knowledge_graph_tasks.KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE,
        payload, max_attempts=3,
    )
    worker_id = "knowledge-graph-worker"
    claimed = task_manager.claim_next_task(worker_id)
    assert claimed is not None and claimed["id"] == task["id"]
    context = TaskContext(
        task_id=task["id"],
        worker_id=worker_id,
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_connection() as connection:
        connection.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )
    reclaimed = task_manager.claim_next_task(worker_id)
    assert reclaimed is not None and reclaimed["id"] == task["id"]
    assert reclaimed["lease_epoch"] > context.lease_epoch

    with pytest.raises(task_manager.TaskManagerError, match="epoch is stale"):
        learning_knowledge_graph._store_edge_review(
            edge["id"], edge["source_sha256"], "accepted",
            {"status": "accepted", "reviews": []},
            context=context,
            expected_task_type=learning_knowledge_graph_tasks.KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )

    with learning_module_connection() as connection:
        saved = connection.execute(
            "SELECT status, review_json FROM learning_knowledge_graph_edges WHERE id=?",
            (edge["id"],),
        ).fetchone()
    assert saved["status"] == "proposed"
    assert saved["review_json"] is None


def test_graph_edge_requires_two_model_reviews_and_live_source(graph_store, monkeypatch):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="causes",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.research_client.fetch_public_document",
        lambda *_args, **_kwargs: SimpleNamespace(text="Official documentation: " + excerpt, title="Source"),
    )
    reviewers = [
        {"reviewer_id": "reviewer-one", "model_id": "model-one", "digest": "digest-one",
         "provider_id": "test", "model": "reviewer-one", "kind": "test"},
        {"reviewer_id": "reviewer-two", "model_id": "model-two", "digest": "digest-two",
         "provider_id": "test", "model": "reviewer-two", "kind": "test"},
    ]
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.list_reviewers",
        lambda: reviewers,
    )

    def run_reviewer(reviewer_id, *_args, **_kwargs):
        reviewer = next(item for item in reviewers if item["reviewer_id"] == reviewer_id)
        return {
            "content": json.dumps({
                "verdict": "supports",
                "rationale": "The excerpt directly supports this causal relationship rather than mere correlation.",
            }),
            "model": reviewer["model"],
            "provider_id": reviewer["provider_id"],
            "digest": reviewer["digest"],
            "model_id": reviewer["model_id"],
            "reviewer_id": reviewer["reviewer_id"],
        }

    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.run_reviewer",
        run_reviewer,
    )

    result = learning_knowledge_graph.review_edge(
        edge["id"], expected_source_sha256=edge["source_sha256"]
    )

    assert result["status"] == "accepted"
    context = learning_knowledge_graph.get_graph_context_for_topic("cache invalidation")
    assert context["status"] == "available"
    assert any(item["relation_type"] == "causes" for item in context["edges"])
    assert len(context["nodes"]) == 2



def test_graph_review_stays_proposed_when_only_one_reviewer_is_available(graph_store, monkeypatch):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="depends_on",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.research_client.fetch_public_document",
        lambda *_args, **_kwargs: SimpleNamespace(text=excerpt, title="Source"),
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.list_reviewers",
        lambda: [{
            "reviewer_id": "only-reviewer", "model_id": "only-model", "digest": "one-digest",
            "provider_id": "test", "model": "only-reviewer", "kind": "test",
        }],
    )

    result = learning_knowledge_graph.review_edge(
        edge["id"], expected_source_sha256=edge["source_sha256"]
    )
    assert result["status"] == "proposed"
    assert result["review"]["status"] == "inconclusive"
    assert learning_knowledge_graph.get_graph_context_for_topic("cache invalidation")["edges"] == []


def test_graph_edge_rejects_self_relation(graph_store):
    source_id, _ = graph_store
    with pytest.raises(ValueError, match="cannot be related to itself"):
        learning_knowledge_graph.propose_edge(
            source_id, source_id, relation_type="supports",
            source_url="https://docs.example.test/cache",
            source_excerpt="This source is long enough to pass the excerpt size validation.",
        )



def test_accepted_causal_edges_cannot_form_a_cycle(graph_store, monkeypatch):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="causes",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.research_client.fetch_public_document",
        lambda *_args, **_kwargs: SimpleNamespace(text=excerpt, title="Source"),
    )
    reviewers = [
        {"reviewer_id": "reviewer-one", "model_id": "model-one", "digest": "digest-one",
         "provider_id": "test", "model": "reviewer-one", "kind": "test"},
        {"reviewer_id": "reviewer-two", "model_id": "model-two", "digest": "digest-two",
         "provider_id": "test", "model": "reviewer-two", "kind": "test"},
    ]
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.list_reviewers",
        lambda: reviewers,
    )

    def run_reviewer(reviewer_id, *_args, **_kwargs):
        reviewer = next(item for item in reviewers if item["reviewer_id"] == reviewer_id)
        return {
            "content": json.dumps({
                "verdict": "supports",
                "rationale": "The source directly supports the causal relationship in the requested scope.",
            }),
            "model": reviewer["model"],
            "provider_id": reviewer["provider_id"],
            "digest": reviewer["digest"],
            "model_id": reviewer["model_id"],
            "reviewer_id": reviewer["reviewer_id"],
        }

    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.run_reviewer",
        run_reviewer,
    )
    reviewed = learning_knowledge_graph.review_edge(
        edge["id"], expected_source_sha256=edge["source_sha256"]
    )
    assert reviewed["status"] == "accepted"

    with pytest.raises(ValueError, match="cycle"):
        learning_knowledge_graph.propose_edge(
            target_id, source_id, relation_type="causes",
            source_url="https://docs.example.test/cache",
            source_excerpt="A different source excerpt for the reverse causal edge.",
        )


def test_graph_review_honors_pause_after_source_fetch_before_model_calls(graph_store, monkeypatch):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="supports",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.research_client.fetch_public_document",
        lambda *_args, **_kwargs: SimpleNamespace(text=excerpt, title="Source"),
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.list_reviewers",
        lambda: pytest.fail("Reviewers must not be resolved after pause."),
    )

    class InterruptingContext:
        def checkpoint(self, value):
            if value.get("stage") == "graph_edge_source_fetch_complete":
                raise TaskInterrupted("Task paused at checkpoint.")

    with pytest.raises(TaskInterrupted, match="paused"):
        learning_knowledge_graph.review_edge(
            edge["id"],
            expected_source_sha256=edge["source_sha256"],
            context=InterruptingContext(),
        )

    with learning_module_connection() as connection:
        stored = connection.execute(
            "SELECT status, review_json FROM learning_knowledge_graph_edges WHERE id=?",
            (edge["id"],),
        ).fetchone()
    assert stored["status"] == "proposed"
    assert stored["review_json"] is None



def test_graph_review_honors_cancel_between_two_reviewer_calls(graph_store, monkeypatch):
    source_id, target_id = graph_store
    excerpt = "The source directly describes how stale cache entries can result after writes."
    edge = learning_knowledge_graph.propose_edge(
        source_id, target_id, relation_type="supports",
        source_url="https://docs.example.test/cache", source_excerpt=excerpt,
    )
    reviewers = [
        {"reviewer_id": "reviewer-one", "model_id": "model-one", "provider_id": "test",
         "digest": "digest-one", "model": "reviewer-one", "kind": "test"},
        {"reviewer_id": "reviewer-two", "model_id": "model-two", "provider_id": "test",
         "digest": "digest-two", "model": "reviewer-two", "kind": "test"},
    ]
    calls = []
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.research_client.fetch_public_document",
        lambda *_args, **_kwargs: SimpleNamespace(text=excerpt, title="Source"),
    )
    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.list_reviewers",
        lambda: reviewers,
    )

    def run_reviewer(reviewer_id, *_args, **_kwargs):
        reviewer = next(item for item in reviewers if item["reviewer_id"] == reviewer_id)
        calls.append(reviewer["model"])
        return {
            "content": json.dumps({
                "verdict": "supports",
                "rationale": "The source directly supports the stated relationship in the requested scope.",
            }),
            "model": reviewer["model"],
            "provider_id": reviewer["provider_id"],
            "digest": reviewer["digest"],
            "model_id": reviewer["model_id"],
            "reviewer_id": reviewer["reviewer_id"],
        }

    monkeypatch.setattr(
        "app.modules.learning.infrastructure.reviewer_client.run_reviewer",
        run_reviewer,
    )

    class InterruptingContext:
        def checkpoint(self, value):
            if value.get("stage") == "graph_edge_reviewer_complete" and value.get("reviewer_index") == 0:
                raise TaskInterrupted("Task cancelled at checkpoint.")

    with pytest.raises(TaskInterrupted, match="cancelled"):
        learning_knowledge_graph.review_edge(
            edge["id"],
            expected_source_sha256=edge["source_sha256"],
            context=InterruptingContext(),
        )

    assert calls == ["reviewer-one"]
    with learning_module_connection() as connection:
        stored = connection.execute(
            "SELECT status, review_json FROM learning_knowledge_graph_edges WHERE id=?",
            (edge["id"],),
        ).fetchone()
    assert stored["status"] == "proposed"
    assert stored["review_json"] is None



def test_graph_review_task_handler_passes_task_context_to_service(monkeypatch):
    context = SimpleNamespace(checkpoints=[])
    context.checkpoint = lambda value: context.checkpoints.append(value)
    captured = {}

    def fake_review_edge(
        edge_id, *, expected_source_sha256, context=None,
        expected_task_type=None, expected_payload=None,
    ):
        captured.update({
            "edge_id": edge_id,
            "source_hash": expected_source_sha256,
            "context": context,
            "task_type": expected_task_type,
            "payload": expected_payload,
        })
        return {"edge_id": edge_id, "status": "accepted"}

    monkeypatch.setattr(learning_knowledge_graph_tasks.learning_knowledge_graph, "review_edge", fake_review_edge)
    result = learning_knowledge_graph_tasks.handle_review_graph_edge(
        {"edge_id": 7, "source_sha256": "a" * 64},
        None,
        context,
    )

    assert result["status"] == "accepted"
    assert captured == {
        "edge_id": 7, "source_hash": "a" * 64, "context": context,
        "task_type": learning_knowledge_graph_tasks.KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE,
        "payload": {"edge_id": 7, "source_sha256": "a" * 64},
    }
    assert [item["stage"] for item in context.checkpoints] == [
        "graph_edge_review_started",
        "graph_edge_review_finished",
    ]
