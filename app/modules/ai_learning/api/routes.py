"""Loopback-only API for the optional AI-learning module."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath
from typing import Any, Literal
import sqlite3
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from ..domain import config
from ..application import service
from ..adapters import browser_automation
from ..infrastructure.database import StoreSchemaError, initialize_store
from .security import require_loopback_client

router = APIRouter(
    prefix="/api/ai-learning",
    tags=["ai-learning"],
    dependencies=[Depends(require_loopback_client)],
)

class CourseCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    provider: str = Field(default="manual", min_length=1, max_length=80)
    language: str = Field(default="fa", min_length=2, max_length=20)
    target_level: str = Field(default="beginner_to_advanced", min_length=1, max_length=80)
    scope_notes: str = Field(default="", max_length=4000)
    model_config = ConfigDict(extra="forbid")

class BrowserOutlineStart(BaseModel):
    course_id: StrictInt = Field(ge=1)
    request_key: str = Field(min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")

class RunCreate(BaseModel):
    course_id: StrictInt = Field(ge=1)
    run_type: Literal["outline", "lesson"]
    topic_ids: list[StrictInt] = Field(default_factory=list, max_length=100)
    selection_mode: Literal["single", "selected", "all_approved"] = "single"
    request_key: str = Field(min_length=1, max_length=100)
    model_config = ConfigDict(extra="forbid")

class LearningResume(BaseModel):
    course_id: StrictInt | None = Field(default=None, ge=1)
    model_config = ConfigDict(extra="forbid")

class BrowserLessonStart(BaseModel):
    course_id: StrictInt = Field(ge=1)
    topic_ids: list[StrictInt] = Field(min_length=1, max_length=10000)
    request_key: str = Field(min_length=1, max_length=100)
    force_retry: bool = False
    model_config = ConfigDict(extra="forbid")

class RunHistoryDelete(BaseModel):
    run_ids: list[StrictInt] = Field(min_length=1, max_length=500)
    model_config = ConfigDict(extra="forbid")

class ResetLearningDataRequest(BaseModel):
    confirmation: Literal["RESET AI LEARNING DATA"]
    model_config = ConfigDict(extra="forbid")

class RunComplete(BaseModel):
    response_text: str = Field(min_length=1)
    model_config = ConfigDict(extra="forbid")

class RunNeedsAction(BaseModel):
    error_code: str = Field(min_length=1, max_length=80)
    error_message: str = Field(min_length=1, max_length=1000)
    response_text: str | None = None
    model_config = ConfigDict(extra="forbid")

class OutlineImport(BaseModel):
    raw_response: str = Field(min_length=1)
    provider: str = Field(default="manual", min_length=1, max_length=80)
    model_config = ConfigDict(extra="forbid")

class TopicCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(default="", max_length=4000)
    parent_topic_id: StrictInt | None = Field(default=None, ge=1)
    model_config = ConfigDict(extra="forbid")

class TopicEdit(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=4000)
    parent_topic_id: StrictInt | None = Field(default=None, ge=1)
    model_config = ConfigDict(extra="forbid")

class PauseState(BaseModel):
    paused: bool
    model_config = ConfigDict(extra="forbid")

class TopicOrder(BaseModel):
    topic_ids: list[StrictInt] = Field(min_length=1, max_length=10000)
    model_config = ConfigDict(extra="forbid")

class TopicDecision(BaseModel):
    topic_ids: list[StrictInt] = Field(min_length=1, max_length=10000)
    decision: str
    model_config = ConfigDict(extra="forbid")

class LessonCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    model_config = ConfigDict(extra="forbid")

class ContentCreate(BaseModel):
    markdown: str = Field(min_length=1)
    raw_response: str | None = None
    source_kind: str = Field(default="manual", max_length=40)
    provider: str = Field(default="manual", max_length=80)
    model_name: str | None = Field(default=None, max_length=120)
    model_config = ConfigDict(extra="forbid")

class ReviewDecision(BaseModel):
    decision: str
    model_config = ConfigDict(extra="forbid")

class QueryFeedback(BaseModel):
    query_trace_id: StrictInt = Field(ge=1)
    rating: Literal[1, -1]
    comment: str = Field(default="", max_length=1000)

    @field_validator("rating", mode="before")
    @classmethod
    def reject_coercive_rating(cls, value: Any) -> Any:
        if type(value) is not int or value not in (-1, 1):
            raise ValueError("rating must be the integer -1 or 1.")
        return value

    model_config = ConfigDict(extra="forbid")

def _ready() -> None:
    if not config.is_enabled():
        raise HTTPException(status_code=404, detail="AI-learning module is disabled.")
    try:
        initialize_store()
    except (StoreSchemaError, sqlite3.DatabaseError) as exc:
        raise HTTPException(status_code=503, detail="AI-learning storage requires reviewed recovery.") from exc

def _call(function, *args, **kwargs):
    _ready()
    try:
        return function(*args, **kwargs)
    except service.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'")) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except sqlite3.DatabaseError as exc:
        raise HTTPException(status_code=503, detail="AI-learning storage is unavailable; inspect local logs and database integrity.") from exc

@router.get("/status")
def status() -> dict[str, Any]:
    return {"enabled": config.is_enabled(), "retrieval_enabled": config.retrieval_is_enabled(),
            "provider_mode": "playwright_visible_chatgpt_ui",
            "note": "The dashboard starts a persistent local Chrome/Playwright worker that interacts with the visible ChatGPT page. No OpenAI API key is used. Successful outlines continue into lesson batches; lessons remain unpublished for review."}

@router.get("/control")
def learning_control() -> dict[str, Any]:
    return _call(service.get_learning_control)


@router.post("/pause")
def pause_learning() -> dict[str, Any]:
    return _call(browser_automation.pause_learning)


@router.post("/resume")
def resume_learning(request: LearningResume) -> dict[str, Any]:
    return _call(browser_automation.resume_learning, request.course_id)


@router.post("/browser/outline", status_code=202)
def start_browser_outline(request: BrowserOutlineStart) -> dict[str, Any]:
    return _call(browser_automation.start_outline, request.course_id, request.request_key)

@router.post("/browser/lessons", status_code=202)
def start_browser_lessons(request: BrowserLessonStart) -> dict[str, Any]:
    return _call(browser_automation.start_lesson_run, request.course_id, request.topic_ids, request.request_key, request.force_retry)

@router.post("/runs", status_code=201)
def create_run(request: RunCreate) -> dict[str, Any]:
    return _call(service.create_run, request.course_id, run_type=request.run_type,
                 topic_ids=request.topic_ids, selection_mode=request.selection_mode,
                 request_key=request.request_key)

@router.get("/runs/{run_id}")
def get_run(run_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.get_run, run_id)

@router.post("/runs/{run_id}/cancel")
def cancel_run(run_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(browser_automation.cancel_run, run_id)

@router.post("/runs/{run_id}/start")
def start_run(run_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.start_run, run_id)

@router.post("/runs/{run_id}/complete")
def complete_run(run_id: Annotated[int, ApiPath(ge=1)], request: RunComplete) -> dict[str, Any]:
    return _call(service.complete_run, run_id, request.response_text)

@router.post("/runs/{run_id}/needs-user-action")
def run_needs_user_action(run_id: Annotated[int, ApiPath(ge=1)], request: RunNeedsAction) -> dict[str, Any]:
    return _call(service.mark_run_needs_user_action, run_id, request.error_code, request.error_message, request.response_text)

@router.post("/courses", status_code=201)
def create_course(request: CourseCreate) -> dict[str, Any]:
    return _call(service.create_course, **request.model_dump())

@router.get("/courses")
def list_courses(limit: int = Query(default=50, ge=1, le=100)) -> dict[str, Any]:
    items = _call(service.list_courses, limit)
    return {"items": items, "count": len(items)}

@router.delete("/courses/{course_id}")
def delete_course(course_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    # Archive to keep existing course/lesson history rather than destroying it.
    return _call(service.soft_delete_course, course_id)

@router.get("/courses/{course_id}")
def get_course(course_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.get_course, course_id)

@router.post("/reset-learning-data")
def reset_learning_data(request: ResetLearningDataRequest) -> dict[str, Any]:
    """Require an explicit server-validated phrase before destructive learning-data reset."""
    if request.confirmation != "RESET AI LEARNING DATA":
        raise HTTPException(status_code=422, detail="Exact reset confirmation is required.")
    return _call(browser_automation.reset_learning_data)

@router.delete("/courses/{course_id}/runs")
def delete_course_runs(course_id: Annotated[int, ApiPath(ge=1)], request: RunHistoryDelete) -> dict[str, Any]:
    return _call(service.delete_course_runs, course_id, request.run_ids)

@router.get("/courses/{course_id}/runs")
def list_course_runs(course_id: Annotated[int, ApiPath(ge=1)], limit: int = Query(default=10, ge=1, le=50)) -> dict[str, Any]:
    items = _call(service.list_course_runs, course_id, limit)
    return {"items": items, "count": len(items)}

@router.post("/courses/{course_id}/outline/import", status_code=201)
def import_outline(course_id: Annotated[int, ApiPath(ge=1)], request: OutlineImport) -> dict[str, Any]:
    return _call(service.import_outline, course_id, request.raw_response, provider=request.provider)

@router.post("/courses/{course_id}/topics", status_code=201)
def add_topic(course_id: Annotated[int, ApiPath(ge=1)], request: TopicCreate) -> dict[str, Any]:
    return _call(service.add_topic, course_id, **request.model_dump())

@router.patch("/topics/{topic_id}")
def edit_topic(topic_id: Annotated[int, ApiPath(ge=1)], request: TopicEdit) -> dict[str, Any]:
    return _call(service.edit_topic, topic_id, **request.model_dump(exclude_unset=True), update_parent="parent_topic_id" in request.model_fields_set)

@router.post("/topics/{topic_id}/pause")
def pause_topic(topic_id: Annotated[int, ApiPath(ge=1)], request: PauseState) -> dict[str, Any]:
    return _call(browser_automation.set_topic_paused, topic_id, request.paused)

@router.put("/courses/{course_id}/topic-order")
def reorder_topics(course_id: Annotated[int, ApiPath(ge=1)], request: TopicOrder) -> dict[str, Any]:
    return {"items": _call(service.reorder_topics, course_id, request.topic_ids)}

@router.post("/topics/decision")
def decide_topics(request: TopicDecision) -> dict[str, Any]:
    return {"updated": _call(service.decide_topics, request.topic_ids, request.decision)}

@router.get("/courses/{course_id}/deleted-lessons")
def list_deleted_lessons(course_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    items = _call(service.list_deleted_lessons, course_id)
    return {"items": items, "count": len(items)}


@router.post("/topics/{topic_id}/lessons", status_code=201)
def create_lesson(topic_id: Annotated[int, ApiPath(ge=1)], request: LessonCreate) -> dict[str, Any]:
    return _call(service.create_lesson, topic_id, request.title)

@router.get("/topics/{topic_id}/lessons")
def list_lessons(topic_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    items = _call(service.list_lessons, topic_id)
    return {"items": items, "count": len(items)}

@router.post("/lessons/{lesson_id}/pause")
def pause_lesson(lesson_id: Annotated[int, ApiPath(ge=1)], request: PauseState) -> dict[str, Any]:
    return _call(service.set_lesson_paused, lesson_id, request.paused)

@router.delete("/topics/{topic_id}")
def delete_topic(topic_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.soft_delete_topic, topic_id)

@router.delete("/lessons/{lesson_id}")
def delete_lesson(lesson_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.soft_delete_lesson, lesson_id)

@router.post("/lessons/{lesson_id}/restore")
def restore_lesson(lesson_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.restore_soft_deleted_lesson, lesson_id)


@router.get("/lessons/{lesson_id}/versions")
def list_versions(lesson_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    items = _call(service.list_versions, lesson_id)
    return {"items": items, "count": len(items)}

@router.post("/lessons/{lesson_id}/versions", status_code=201)
def add_content(lesson_id: Annotated[int, ApiPath(ge=1)], request: ContentCreate) -> dict[str, Any]:
    return _call(service.add_content_version, lesson_id, **request.model_dump())

@router.get("/versions/{version_id}")
def get_content_version(version_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.get_content_version, version_id)

@router.get("/versions/{version_id}/sources")
def get_content_sources(version_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    items = _call(service.list_content_sources, version_id)
    return {"items": items, "count": len(items)}

@router.post("/sources/{source_id}/check")
def check_content_source(source_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.check_content_source, source_id)

@router.patch("/lessons/{lesson_id}")
def edit_lesson(lesson_id: Annotated[int, ApiPath(ge=1)], request: LessonCreate) -> dict[str, Any]:
    return _call(service.edit_lesson, lesson_id, request.title)

@router.post("/versions/{version_id}/review")
def review_content(version_id: Annotated[int, ApiPath(ge=1)], request: ReviewDecision) -> dict[str, Any]:
    return _call(service.review_content, version_id, request.decision)


@router.delete("/versions/{version_id}")
def delete_rejected_content_version(version_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.delete_rejected_content_version, version_id)

@router.post("/versions/{version_id}/publish")
def publish_content(version_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.publish_content, version_id)

@router.post("/versions/{version_id}/unpublish")
def unpublish_content(version_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    return _call(service.unpublish_content, version_id)

@router.get("/search")
def search(query: str = Query(min_length=1, max_length=2000), limit: int = Query(default=8, ge=1, le=20)) -> dict[str, Any]:
    if not config.retrieval_is_enabled():
        raise HTTPException(status_code=404, detail="AI-learning knowledge retrieval is disabled.")
    result = _call(service.search_knowledge, query, limit)
    trace_id = _call(service.record_query_trace, query, [int(item["chunk_id"]) for item in result["items"]])
    return {**result, "trace_id": trace_id}


@router.post("/feedback", status_code=201)
def submit_query_feedback(request: QueryFeedback) -> dict[str, Any]:
    return _call(
        service.submit_query_feedback,
        request.query_trace_id,
        request.rating,
        request.comment,
    )


@router.get("/feedback/summary")
def get_query_feedback_summary() -> dict[str, Any]:
    return _call(service.query_feedback_summary)
