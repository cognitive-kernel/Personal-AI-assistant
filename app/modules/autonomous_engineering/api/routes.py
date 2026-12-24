"""HTTP route composition for the Autonomous Engineering feature.

The route factory receives a resolver from the application facade. This keeps
route modules independent of the facade while preserving the established
monkeypatch/compatibility seams for existing callers and tests.
"""

from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

import uuid
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Request

from ..contracts import (
    CancelRequest,
    ClearEngineeringQueueRequest,
    CloudTaskRequest,
    CloudProviderSettings,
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
    setup_broker: Callable[[], dict[str, Any]],
    broker_setup_error: type[BaseException],
):
    """Build the feature router and return compatibility handler exports."""
    if not callable(setup_broker):
        raise ValueError("setup_broker must be callable.")
    if not isinstance(broker_setup_error, type) or not issubclass(broker_setup_error, BaseException):
        raise ValueError("broker_setup_error must be an exception type.")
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
        try:
            return setup_broker()
        except broker_setup_error as exc:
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


    @router.get("/cloud/provider-settings")
    def get_autonomous_engineering_cloud_provider_settings() -> dict[str, Any]:
        return resolve_dependency("_settings_backend").get_cloud_provider_settings(
            which=resolve_dependency("shutil").which,
            run_command=resolve_dependency("_cloud_settings_run"),
            repository=resolve_dependency("_repository")(),
        )

    exports["get_autonomous_engineering_cloud_provider_settings"] = get_autonomous_engineering_cloud_provider_settings

    @router.post("/cloud/provider-settings", status_code=200)
    def save_autonomous_engineering_cloud_provider_settings(
        payload: CloudProviderSettings,
    ) -> dict[str, Any]:
        return resolve_dependency("_settings_backend").save_cloud_provider_settings(
            payload,
            which=resolve_dependency("shutil").which,
            run_command=resolve_dependency("_cloud_settings_run"),
            save_repository_variables=resolve_dependency("_save_repository_variables"),
            repository=resolve_dependency("_repository")(),
        )

    exports["save_autonomous_engineering_cloud_provider_settings"] = save_autonomous_engineering_cloud_provider_settings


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

    @router.post("/cloud/dispatch", status_code=202)
    def dispatch_autonomous_engineering_cloud(payload: CloudTaskRequest) -> dict[str, Any]:
        return resolve_dependency("_dispatch_cloud_task")(payload)

    exports["dispatch_autonomous_engineering_cloud"] = dispatch_autonomous_engineering_cloud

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

    @router.delete("/runs", status_code=202)
    def delete_all_autonomous_engineering_runs(confirm: bool = False) -> dict[str, Any]:
        if confirm is not True:
            raise HTTPException(status_code=422, detail="برای حذف گروهی سوابق، تأیید صریح لازم است.")
        client = resolve_dependency("_task_runtime_client")
        try:
            task = client.create_managed_task(
                "autonomous_engineering.cleanup_runs",
                {"confirm": True},
                dedupe_key=f"autonomous-engineering:cleanup-runs:{uuid.uuid4().hex}",
            )
        except client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="Task Runtime برای پاک‌سازی پایدار در دسترس نیست.") from exc
        return {
            "contract_version": 1,
            "task_id": task["id"],
            "task_type": task["task_type"],
            "status": task["status"],
            "message": "پاک‌سازی پایدار در صف Task Runtime ثبت شد.",
        }

    exports["delete_all_autonomous_engineering_runs"] = delete_all_autonomous_engineering_runs

    @router.get("/runs/cleanup/{task_id}")
    def get_autonomous_engineering_cleanup_status(task_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        client = resolve_dependency("_task_runtime_client")
        try:
            task = client.get_task(task_id)
        except client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="وضعیت پاک‌سازی از Task Runtime دریافت نشد.") from exc
        if task is None or task.get("task_type") not in {
            "autonomous_engineering.cleanup_runs",
            "autonomous_engineering.cleanup_snapshot",
            "autonomous_engineering.cleanup_batch",
        }:
            raise HTTPException(status_code=404, detail="عملیات پاک‌سازی پیدا نشد.")
        return {"contract_version": 1, "task": task}

    exports["get_autonomous_engineering_cleanup_status"] = get_autonomous_engineering_cleanup_status

    @router.post("/v1/tasks/execute")
    def execute_autonomous_engineering_task(request: dict[str, Any]) -> dict[str, Any]:
        required = {"contract_version", "task_type", "task_id", "worker_id", "lease_epoch", "payload", "checkpoint"}
        supported_types = {
            "autonomous_engineering.cleanup_runs",
            "autonomous_engineering.cleanup_snapshot",
            "autonomous_engineering.cleanup_batch",
        }
        if not isinstance(request, dict) or set(request) != required:
            raise HTTPException(status_code=422, detail="ساختار درخواست اجرای Task معتبر نیست.")
        if (
            type(request.get("contract_version")) is not int
            or request["contract_version"] != 1
            or not isinstance(request.get("task_type"), str)
            or request["task_type"] not in supported_types
        ):
            raise HTTPException(status_code=422, detail="نوع یا نسخه Task پشتیبانی نمی‌شود.")
        if (
            type(request.get("task_id")) is not int or request["task_id"] < 1
            or not isinstance(request.get("worker_id"), str) or not 1 <= len(request["worker_id"].strip()) <= 200
            or type(request.get("lease_epoch")) is not int or request["lease_epoch"] < 1
            or not isinstance(request.get("payload"), dict)
            or (request.get("checkpoint") is not None and not isinstance(request["checkpoint"], dict))
        ):
            raise HTTPException(status_code=422, detail="شناسه یا داده‌های اجرای Task معتبر نیستند.")

        client = resolve_dependency("_task_runtime_client")

        def get_managed_task(task_id: int) -> dict[str, Any] | None:
            try:
                return client.get_task(task_id)
            except client.TaskRuntimeUnavailable as exc:
                raise HTTPException(status_code=503, detail="دریافت وضعیت Task از Task Runtime ناموفق بود.") from exc

        try:
            current_task = get_managed_task(request["task_id"])
        except client.TaskRuntimeUnavailable as exc:
            raise HTTPException(status_code=503, detail="مالکیت Task از Task Runtime تأیید نشد.") from exc
        if (
            current_task is None
            or current_task.get("status") != "running"
            or current_task.get("task_type") != request["task_type"]
            or current_task.get("payload") != request["payload"]
        ):
            raise HTTPException(status_code=409, detail="Task جاری، payload یا وضعیت مالکیت آن معتبر نیست.")

        def save_checkpoint(value: dict[str, Any]) -> dict[str, Any]:
            try:
                saved = client.save_checkpoint(
                    request["task_id"], request["worker_id"], request["lease_epoch"], value
                )
            except client.TaskRuntimeUnavailable as exc:
                raise HTTPException(status_code=503, detail="ذخیره Checkpoint در Task Runtime ناموفق بود.") from exc
            if saved.get("status") in {"paused", "cancelled"}:
                raise HTTPException(
                    status_code=409,
                    detail={"error_code": "task_interrupted", "message": "Task متوقف یا لغو شد."},
                )
            return saved

        def create_managed_task(
            task_type: str,
            payload: dict[str, Any],
            *,
            dedupe_key: str,
            parent_context: dict[str, Any],
            expected_task_type: str,
            expected_payload: dict[str, Any],
            max_attempts: int = 3,
        ) -> dict[str, Any]:
            try:
                return client.create_managed_task(
                    task_type,
                    payload,
                    dedupe_key=dedupe_key,
                    parent_context=parent_context,
                    expected_task_type=expected_task_type,
                    expected_payload=expected_payload,
                    max_attempts=max_attempts,
                )
            except client.TaskRuntimeUnavailable as exc:
                raise HTTPException(status_code=503, detail="ثبت batch در Task Runtime ناموفق بود؛ عملیات قابل بازیابی است.") from exc

        from ..application.cleanup_tasks import (
            BATCH_TASK_TYPE,
            SNAPSHOT_TASK_TYPE,
            TASK_TYPE,
            handle_cleanup_batch,
            handle_cleanup_snapshot_task,
            handle_cleanup_task,
        )
        try:
            if request["task_type"] == TASK_TYPE:
                result = handle_cleanup_task(
                    request["payload"],
                    request["checkpoint"],
                    task_id=request["task_id"],
                    worker_id=request["worker_id"],
                    lease_epoch=request["lease_epoch"],
                    create_managed_task=create_managed_task,
                )
            elif request["task_type"] == SNAPSHOT_TASK_TYPE:
                result = handle_cleanup_snapshot_task(
                    request["payload"],
                    request["checkpoint"],
                    task_id=request["task_id"],
                    worker_id=request["worker_id"],
                    lease_epoch=request["lease_epoch"],
                    get_task=get_managed_task,
                    authenticated_gh=resolve_dependency("_authenticated_gh"),
                    github_api_json=resolve_dependency("_github_api_json"),
                    workflow=resolve_dependency("_WORKFLOW"),
                    require_all_remote_runs_idle=lambda gh, *, github_api_json: resolve_dependency(
                        "_github_adapter"
                    ).require_all_remote_runs_idle(gh, github_api_json=github_api_json),
                    create_managed_task=create_managed_task,
                    save_checkpoint=save_checkpoint,
                )
            elif request["task_type"] == BATCH_TASK_TYPE:
                result = handle_cleanup_batch(
                    request["payload"],
                    request["checkpoint"],
                    task_id=request["task_id"],
                    worker_id=request["worker_id"],
                    lease_epoch=request["lease_epoch"],
                    get_task=get_managed_task,
                    authenticated_gh=resolve_dependency("_authenticated_gh"),
                    github_api_json=resolve_dependency("_github_api_json"),
                    workflow=resolve_dependency("_WORKFLOW"),
                    require_all_remote_runs_idle=lambda gh, *, github_api_json: resolve_dependency(
                        "_github_adapter"
                    ).require_all_remote_runs_idle(gh, github_api_json=github_api_json),
                    verified_workflow_run=resolve_dependency("_verified_workflow_run"),
                    run_command=resolve_dependency("_run"),
                    repository=resolve_dependency("_repository"),
                    create_managed_task=create_managed_task,
                    save_checkpoint=save_checkpoint,
                )
            else:
                raise HTTPException(status_code=422, detail="Task type is not handled by Autonomous Engineering.")
        except HTTPException as exc:
            if exc.status_code in {404, 409, 413, 422}:
                raise
            raise HTTPException(status_code=503, detail="اجرای پاک‌سازی با خطای موقت متوقف شد؛ Task قابل بازیابی است.") from exc
        except (ValueError, TypeError) as exc:
            raise HTTPException(status_code=422, detail="Checkpoint یا payload پاک‌سازی معتبر نیست.") from exc
        return {"contract_version": 1, "result": result}

    exports["execute_autonomous_engineering_task"] = execute_autonomous_engineering_task

    @router.get("/runs/{run_id}/logs")
    def autonomous_engineering_run_logs(run_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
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
    def delete_autonomous_engineering_run(run_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
        return resolve_dependency("_run_operations").delete_run(
            run_id,
            _authenticated_gh=resolve_dependency("_authenticated_gh"),
            _verified_workflow_run=resolve_dependency("_verified_workflow_run"),
            _run=resolve_dependency("_run"),
            _repository=resolve_dependency("_repository"),
        )

    exports["delete_autonomous_engineering_run"] = delete_autonomous_engineering_run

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
