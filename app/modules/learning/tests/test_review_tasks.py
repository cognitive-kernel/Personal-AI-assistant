from app.modules.learning.application import review_tasks


class _TaskRuntime:
    def __init__(self):
        self.calls = []

    def create_managed_task(self, task_type, payload, **kwargs):
        self.calls.append((task_type, payload, kwargs))
        return {"id": 88, "task_type": task_type, "payload": payload, "status": "queued"}


def test_candidate_review_enqueue_uses_versioned_task_runtime_port():
    runtime = _TaskRuntime()
    result = review_tasks.enqueue_candidate_review(
        4, content_sha256="a" * 64, query="review topic", web_mode="search",
        request_id="review-1", task_runtime=runtime,
    )
    assert result["id"] == 88
    assert runtime.calls[0][0] == "learning.review_candidate"
    assert runtime.calls[0][1] == {"candidate_id": 4, "query": "review topic", "web_mode": "search"}
    assert runtime.calls[0][2]["dedupe_key"].startswith("learning-candidate-review:4:")


def test_sandbox_review_enqueue_degrades_when_task_runtime_is_unavailable():
    class Unavailable:
        @staticmethod
        def create_managed_task(*_args, **_kwargs):
            return None

    result = review_tasks.enqueue_candidate_sandbox_review(
        4, content_sha256="a" * 64, test_plan_sha256="b" * 64,
        request_id="sandbox-1", task_runtime=Unavailable(),
    )
    assert result["id"] is None
    assert result["status"] == "unavailable"
    assert result["task_type"] == "learning.sandbox_candidate"
