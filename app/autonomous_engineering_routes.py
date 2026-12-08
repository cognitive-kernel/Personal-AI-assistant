"""HTTP route composition for the Autonomous Engineering feature.

The route factory receives a resolver from the application facade. This keeps
route modules independent of the facade while preserving the established
monkeypatch/compatibility seams for existing callers and tests.
"""

from __future__ import annotations

import uuid
from typing import Any, Callable

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request

from .autonomous_engineering_contracts import (
    CancelRequest,
    ClearEngineeringQueueRequest,
    CORRELATION_ID_PATTERN,
    EngineeringSettings,
    ManualTaskRequest,
    ModelPullRequest,
)


def build_autonomous_engineering_router(
    *,
    resolve_dependency: Callable[[str], Any],
    route_class,
    loopback_dependency,
):
    """Build the feature router and return compatibility handler exports."""
    router = APIRouter(
        prefix="/api/autonomous-engineering",
        tags=["autonomous-engineering"],
        route_class=route_class,
        dependencies=[Depends(loopback_dependency)],
    )
    exports: dict[str, Callable[..., Any]] = {}

    @router.get("/status")
    def autonomous_engineering_status() -> dict[str, Any]:
        return resolve_dependency("collect_status")()

    exports["autonomous_engineering_status"] = autonomous_engineering_status

    @router.post("/broker/setup")
    def autonomous_engineering_setup_broker() -> dict[str, Any]:
        from .autonomous_engineering_broker_setup import BrokerSetupError, setup_state_broker

        try:
            return setup_state_broker()
        except BrokerSetupError as exc:
            error = HTTPException(
                status_code=exc.status_code,
                detail=str(exc),
                headers={
                    "X-Error-Code": exc.code,
                    "X-Retryable": "true" if exc.retryable else "false",
                },
            )
            error.safe_details = exc.safe_details
            raise error from exc

    exports["autonomous_engineering_setup_broker"] = autonomous_engineering_setup_broker

    @router.post("/state/migration/stage")
    def stage_autonomous_engineering_migration() -> dict[str, Any]:
        return resolve_dependency("_migration_service").stage_native_state_migration(
            native_state_enabled=resolve_dependency("_native_config").native_state_enabled,
            authenticated_gh=resolve_dependency("_authenticated_gh"),
            run_command=resolve_dependency("_run"),
            repository=resolve_dependency("_repository"),
            is_windows=resolve_dependency("_is_windows"),
            machine_state_directory=resolve_dependency("machine_configured_state_directory"),
            github_api_json=resolve_dependency("_github_api_json"),
            require_all_remote_runs_idle=resolve_dependency(
                "_github_adapter"
            ).require_all_remote_runs_idle,
        )

    exports["stage_autonomous_engineering_migration"] = stage_autonomous_engineering_migration

    @router.post("/models/pull", status_code=202)
    def autonomous_engineering_pull_model(payload: ModelPullRequest) -> dict[str, Any]:
        try:
            return resolve_dependency("start_model_pull")(payload.model)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    exports["autonomous_engineering_pull_model"] = autonomous_engineering_pull_model

    @router.get("/models/pull/{job_id}")
    def autonomous_engineering_model_pull_status(job_id: str) -> dict[str, Any]:
        state = resolve_dependency("get_model_pull")(job_id)
        if state is None:
            raise HTTPException(
                status_code=404,
                detail="شناسهٔ عملیات دانلود مدل معتبر یا موجود نیست.",
            )
        return state

    exports["autonomous_engineering_model_pull_status"] = autonomous_engineering_model_pull_status

    @router.get("/progress")
    def autonomous_engineering_progress(
        period: str = "daily",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        result = resolve_dependency("get_progress")(
            period=period,
            start_date=start_date,
            end_date=end_date,
        )
        result["current"] = resolve_dependency("_enrich_progress_from_github")(
            result.get("current")
        )
        return result

    exports["autonomous_engineering_progress"] = autonomous_engineering_progress

    @router.post("/settings", status_code=200)
    def save_autonomous_engineering_settings(
        payload: EngineeringSettings,
    ) -> dict[str, Any]:
        return resolve_dependency("_settings_backend").save_settings(
            payload,
            model_pattern=resolve_dependency("_MODEL_PATTERN"),
            allowed_interval_hours=resolve_dependency("_ALLOWED_INTERVAL_HOURS"),
            is_codex_context_variant=resolve_dependency("_is_codex_context_variant"),
            ollama_status=resolve_dependency("_ollama_status"),
            which=resolve_dependency("shutil").which,
            run_command=resolve_dependency("_run"),
            save_repository_variables=resolve_dependency("_save_repository_variables"),
        )

    exports["save_autonomous_engineering_settings"] = save_autonomous_engineering_settings

    @router.post("/dispatch", status_code=202)
    def dispatch_autonomous_engineering(
        payload: ManualTaskRequest | None = None,
        request: Request = None,
    ) -> dict[str, Any]:
        request_state = getattr(request, "state", None)
        correlation_id = getattr(request_state, "correlation_id", None)
        if not isinstance(correlation_id, str) or not CORRELATION_ID_PATTERN.fullmatch(correlation_id):
            correlation_id = uuid.uuid4().hex
        return resolve_dependency("_dispatch_with_admission")(
            payload,
            correlation_id=correlation_id,
        )

    exports["dispatch_autonomous_engineering"] = dispatch_autonomous_engineering

    @router.post("/tasks/clear", status_code=202)
    def clear_autonomous_engineering_queue(
        payload: ClearEngineeringQueueRequest,
    ) -> dict[str, Any]:
        return resolve_dependency("_control").clear_queue(
            payload.confirm,
            authenticated_gh=resolve_dependency("_authenticated_gh"),
            github_api_json=resolve_dependency("_github_api_json"),
            has_open_autonomous_pr=resolve_dependency("_has_open_autonomous_pr"),
            run_command=resolve_dependency("_run"),
            repository=resolve_dependency("_repository"),
            workflow=resolve_dependency("_WORKFLOW"),
            control_lock=resolve_dependency("_DISPATCH_REQUEST_LOCK"),
            dispatch_admission_lock=resolve_dependency("dispatch_admission_lock"),
        )

    exports["clear_autonomous_engineering_queue"] = clear_autonomous_engineering_queue

    @router.post("/pause")
    def pause_autonomous_engineering() -> dict[str, Any]:
        return resolve_dependency("_control").pause(
            _DISPATCH_REQUEST_LOCK=resolve_dependency("_DISPATCH_REQUEST_LOCK"),
            which=resolve_dependency("shutil").which,
            _run=resolve_dependency("_run"),
            _repository=resolve_dependency("_repository"),
        )

    exports["pause_autonomous_engineering"] = pause_autonomous_engineering

    @router.post("/resume")
    def resume_autonomous_engineering(request: Request = None) -> dict[str, Any]:
        request_state = getattr(request, "state", None)
        correlation_id = getattr(request_state, "correlation_id", None)
        if not isinstance(correlation_id, str) or not CORRELATION_ID_PATTERN.fullmatch(correlation_id):
            correlation_id = uuid.uuid4().hex
        result = resolve_dependency("_dispatch_with_admission")(
            None,
            correlation_id=correlation_id,
            resume_once=True,
        )
        result["message"] = (
            "توقف برداشته شد و اجرای فعال ادامه می‌یابد؛ Workflow تکراری ارسال نشد."
            if result.get("dispatch_status") == "existing_run_active"
            else "ادامه از وضعیت ذخیره‌شده درخواست شد؛ در حالت زمان‌بندی‌شده این اجرا یک‌باره است."
        )
        return result

    exports["resume_autonomous_engineering"] = resume_autonomous_engineering

    @router.post("/cancel")
    def cancel_autonomous_engineering(payload: CancelRequest) -> dict[str, Any]:
        control_lock = resolve_dependency("_DISPATCH_REQUEST_LOCK")
        if not control_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=409,
                detail="ثبت، ادامه یا لغو اجرای دیگری در حال انجام است؛ پس از پایان آن دوباره تلاش کنید.",
                headers={
                    "X-Error-Code": "AUTONOMOUS_CANCEL_IN_PROGRESS",
                    "X-Retryable": "false",
                },
            )
        try:
            return resolve_dependency("_cancel_autonomous_engineering_locked")(payload)
        finally:
            control_lock.release()

    exports["cancel_autonomous_engineering"] = cancel_autonomous_engineering

    @router.get("/runs")
    def autonomous_engineering_runs() -> dict[str, Any]:
        gh = resolve_dependency("_authenticated_gh")()
        return {
            "runs": resolve_dependency("_workflow_runs")(gh),
            "repository": resolve_dependency("_repository")(),
            "workflow": resolve_dependency("_WORKFLOW"),
        }

    exports["autonomous_engineering_runs"] = autonomous_engineering_runs

    @router.get("/runs/{run_id}/logs")
    def autonomous_engineering_run_logs(run_id: int) -> dict[str, Any]:
        return resolve_dependency("_run_operations").run_logs(
            run_id,
            _authenticated_gh=resolve_dependency("_authenticated_gh"),
            _verified_workflow_run=resolve_dependency("_verified_workflow_run"),
            _github_api_json=resolve_dependency("_github_api_json"),
            _run=resolve_dependency("_run"),
            _repository=resolve_dependency("_repository"),
            _read_run_diagnostics=resolve_dependency("_read_run_diagnostics"),
            _MAX_DASHBOARD_LOG_CHARS=resolve_dependency("_MAX_DASHBOARD_LOG_CHARS"),
            _sanitize_workflow_log=resolve_dependency("_sanitize_workflow_log"),
            _workflow_failure_summary=resolve_dependency("_workflow_failure_summary"),
        )

    exports["autonomous_engineering_run_logs"] = autonomous_engineering_run_logs

    @router.delete("/runs/{run_id}")
    def delete_autonomous_engineering_run(run_id: int) -> dict[str, Any]:
        return resolve_dependency("_run_operations").delete_run(
            run_id,
            _authenticated_gh=resolve_dependency("_authenticated_gh"),
            _verified_workflow_run=resolve_dependency("_verified_workflow_run"),
            _run=resolve_dependency("_run"),
            _repository=resolve_dependency("_repository"),
        )

    exports["delete_autonomous_engineering_run"] = delete_autonomous_engineering_run

    @router.post("/runs/cleanup", status_code=202)
    def start_autonomous_engineering_runs_cleanup(
        background_tasks: BackgroundTasks, confirm: bool = Query(default=False),
    ) -> dict[str, Any]:
        if not confirm:
            raise HTTPException(status_code=422, detail="برای حذف گروهی باید تأیید صریح ارسال شود.")
        gh = resolve_dependency("_authenticated_gh")()
        return resolve_dependency("_bulk_cleanup").start_cleanup(
            background_tasks,
            gh=gh,
            github_api_json=resolve_dependency("_github_api_json"),
            run_command=resolve_dependency("_run"),
            repository=resolve_dependency("_repository")(),
            verified_workflow_run=resolve_dependency("_verified_workflow_run"),
        )

    exports["start_autonomous_engineering_runs_cleanup"] = start_autonomous_engineering_runs_cleanup

    @router.get("/runs/cleanup/{job_id}")
    def autonomous_engineering_runs_cleanup_status(job_id: str) -> dict[str, Any]:
        state = resolve_dependency("_bulk_cleanup").get_cleanup_status(job_id)
        if state is None:
            raise HTTPException(status_code=404, detail="شناسهٔ پاک‌سازی معتبر یا موجود نیست.")
        return state

    exports["autonomous_engineering_runs_cleanup_status"] = autonomous_engineering_runs_cleanup_status

    @router.post("/cleanup")
    def cleanup_autonomous_engineering_temporary_data() -> dict[str, Any]:
        return resolve_dependency("_cleanup").clean_when_idle(
            broker_owns_cleanup=resolve_dependency("_broker_owns_cleanup")(),
            require_idle=resolve_dependency("_ensure_no_active_workflow"),
            clean_locked=resolve_dependency("_cleanup_autonomous_engineering_temporary_data_locked"),
            repository_execution_lock=resolve_dependency("repository_execution_lock"),
        )

    exports["cleanup_autonomous_engineering_temporary_data"] = cleanup_autonomous_engineering_temporary_data

    return router, exports
