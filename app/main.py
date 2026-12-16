from __future__ import annotations

import asyncio
from typing import Annotated
from fastapi import Path as ApiPath
import ipaddress
import math
import os
import re
import sqlite3
from contextlib import asynccontextmanager
import logging
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any, Literal
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt, ConfigDict
from . import backup_scheduler, assessment_review, browser_learning, chat_history, learning_capabilities_routes, learning_recommendations, spaced_repetition, chat_research, cloud_resources, curricula, db, experience, learning, ollama, storage_health, storage_routes, task_manager
from .modules.llm_runtime.api.routes import router as llm_runtime_api_router
from .modules.learning.api.task_execution import router as learning_task_execution_router
from .modules import knowledge as knowledge_module, learning as learning_module, sandbox as sandbox_module
from .modules.task_runtime.api import start_worker_lanes, stop_workers, workers_running
from .learning_tasks import list_learning_escalations, reconcile_queued_learning_tasks, resolve_learning_escalation
from .modules.learning.api import curriculum_tasks as learning_curriculum_tasks
from .learning_observability import collect_learning_operational_metrics
from .config import defaults
from .hardware import detect_hardware, runtime_limits
from .task_routes import require_loopback_client, router as task_router
from .host.adapters.cloud_resource_routes import router as cloud_resource_router
from .host.module_registry import discover_task_handlers
from .host.adapters.learning_task_routes import job_router as learning_job_router, router as learning_task_router
from .host.adapters.learning.review_api import router as learning_review_api_router
from .host.adapters.research.source_api import router as research_source_api_router
from .sandbox_routes import router as sandbox_router
from .experience_routes import router as experience_router, experience_v1_router
from .modules.experience import service as experience_service
from .research_routes import router as research_router
from .programming_routes import router as programming_router
from .self_improvement_routes import router as self_improvement_router
from .factual_verification_routes import router as factual_verification_router
from .modules.chat.api.routes import router as chat_router
from .learning_candidate_routes import router as learning_candidate_router
from .host.adapters.learning.chat_candidates import router as learning_chat_candidate_router
from .modules.learning import migrate_legacy_chat_candidates
from .learning_review_routes import router as learning_review_router
from .learning_source_sync_routes import router as learning_source_sync_router
from .knowledge_base_routes import router as knowledge_base_router
from .curriculum_evolution_routes import router as curriculum_evolution_router
from .learning_prerequisites_routes import router as learning_prerequisites_router
from .learning_knowledge_graph_routes import router as learning_knowledge_graph_router
from .knowledge_lifecycle_routes import router as knowledge_lifecycle_router
from .ai_learning.routes import router as ai_learning_router
from .ai_learning import config as ai_learning_config, integration as ai_learning_integration, service as ai_learning_service
from .ai_learning import browser_automation as ai_learning_browser_automation
from .ai_learning.ui import router as ai_learning_ui_router
from .autonomous_engineering import router as autonomous_engineering_router
from .schema_migrations import UntrackedSchemaError

@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Run Host lifecycle work and supervised periodic maintenance."""
    maintenance_task: asyncio.Task[None] | None = None
    try:
        await run_in_threadpool(startup)
        if _startup_storage_error is None:
            maintenance_task = asyncio.create_task(
                _ai_learning_maintenance_loop(),
                name="host-runtime-maintenance",
            )
        yield
    finally:
        if maintenance_task is not None:
            maintenance_task.cancel()
            try:
                await maintenance_task
            except asyncio.CancelledError:
                pass
        await run_in_threadpool(shutdown)


app = FastAPI(
    title="Personal AI Assistant",
    version="0.1.0",
    description="Local-first personal assistant; learning storage is isolated from settings.",
    lifespan=lifespan,
)
app.include_router(llm_runtime_api_router)

app.include_router(task_router)
app.include_router(learning_task_router)
app.include_router(learning_job_router)
app.include_router(learning_task_execution_router)
app.include_router(learning_review_api_router)
app.include_router(cloud_resource_router)
app.include_router(sandbox_router)
app.include_router(experience_router)
app.include_router(experience_v1_router)
app.include_router(research_router)
app.include_router(research_source_api_router)
app.include_router(programming_router)
app.include_router(self_improvement_router)
app.include_router(factual_verification_router)
app.include_router(learning_candidate_router)
app.include_router(learning_chat_candidate_router)
app.include_router(learning_review_router)
app.include_router(learning_source_sync_router)
app.include_router(curriculum_evolution_router)
app.include_router(learning_prerequisites_router)
app.include_router(learning_knowledge_graph_router)
app.include_router(knowledge_lifecycle_router)
app.include_router(knowledge_base_router)
app.include_router(learning_capabilities_routes.router)
app.include_router(ai_learning_router)
app.include_router(ai_learning_ui_router)
app.include_router(autonomous_engineering_router)
app.include_router(storage_routes.router)
app.include_router(chat_router)

logger = logging.getLogger("personal_ai_assistant.http")

# توضیح فارسی برای 404ها؛ این لاگ‌ها علت احتمالی را مشخص می‌کنند و جایگزین رفع خطای واقعی نیستند.
_KNOWN_404_EXPLANATIONS = {
    "/learning/status": "مسیر وضعیت یادگیری در نسخه فعلی تعریف نشده است؛ نسخه جدید برنامه را دریافت و سرور را دوباره اجرا کنید.",
    "/learning/active": "مسیر کارهای فعال یادگیری در نسخه فعلی تعریف نشده است؛ نسخه جدید برنامه را دریافت و سرور را دوباره اجرا کنید.",
    "/scheduler/status": "مسیر وضعیت زمان‌بند تعریف نشده است؛ ممکن است زمان‌بندی خودکار هنوز پیاده‌سازی نشده باشد.",
    "/.well-known/appspecific/com.chrome.devtools.json": "درخواست خودکار Chrome DevTools است؛ معمولاً برای عملکرد برنامه ضروری نیست و می‌توان آن را نادیده گرفت.",
}

@app.middleware("http")
async def log_http_error_explanation(request, call_next):
    response = await call_next(request)
    if response.status_code == 404:
        path = request.url.path
        explanation = _KNOWN_404_EXPLANATIONS.get(
            path,
            "مسیر در سرور پیدا نشد؛ آدرس درخواست، نسخه اجراشده برنامه و endpointهای تعریف‌شده را بررسی کنید.",
        )
        # درخواست شناخته‌شده DevTools خطای کاربردی محسوب نمی‌شود؛ سایر 404ها هشدار هستند.
        if path == "/.well-known/appspecific/com.chrome.devtools.json":
            logger.info("توضیح فارسی 404 | مسیر: %s | دلیل: %s", path, explanation)
        else:
            logger.warning("توضیح فارسی 404 | مسیر: %s | دلیل: %s", path, explanation)
    path = request.url.path
    if (
        path.startswith("/api/autonomous-engineering/")
        or path == "/api/autonomous-engineering"
    ) and response.status_code in {404, 405} and not response.headers.get("X-Error-Code"):
        correlation_id = uuid.uuid4().hex
        status_code = response.status_code
        code = (
            "AUTONOMOUS_ENGINEERING_NOT_FOUND"
            if status_code == 404
            else "AUTONOMOUS_ENGINEERING_METHOD_NOT_ALLOWED"
        )
        message = (
            "مسیر در ماژول Autonomous Engineering پیدا نشد."
            if status_code == 404
            else "روش HTTP برای این مسیر پشتیبانی نمی‌شود."
        )
        logger.warning(
            "Autonomous Engineering unmatched route; status_code=%s code=%s correlation_id=%s",
            status_code,
            code,
            correlation_id,
        )
        return JSONResponse(
            status_code=status_code,
            content={
                "detail": message,
                "code": code,
                "message": message,
                "correlation_id": correlation_id,
                "retryable": False,
                "safe_details": {},
            },
            headers={
                "X-Correlation-ID": correlation_id,
                "X-Error-Code": code,
                "X-Retryable": "false",
            },
        )
    return response


@app.middleware("http")
async def report_storage_schema_block(request, call_next):
    """Keep the local dashboard available when a legacy DB needs reviewed recovery."""
    if _startup_storage_error and request.url.path not in {
        "/", "/api/health", "/openapi.json", "/docs", "/redoc"
    } and not request.url.path.startswith("/static/"):
        return JSONResponse(
            status_code=503,
            content={
                "detail": (
                    "راه‌اندازی پایگاه داده متوقف شد، چون ساختار دیتابیس موجود با نسخه‌های "
                    "ثبت‌شده سازگار نیست. هیچ مهاجرت یا تعمیری انجام نشده است. "
                    "گزارش فقط‌خواندنی scripts/inspect_sqlite_schema.py را اجرا کنید؛ "
                    "دیتابیس را حذف یا بازنشانی نکنید."
                ),
                "code": "untracked_storage_schema",
                "recovery_command": (
                    "python scripts/inspect_sqlite_schema.py <database-path> "
                    "--kind learning --output <report-path>"
                ),
            },
        )
    return await call_next(request)


def _origin_matches_request(request: Request, origin: str) -> bool:
    """Compare a serialized browser Origin with the exact local request origin."""
    try:
        parsed = urlsplit(origin)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path != ""
            or parsed.query
            or parsed.fragment
            or parsed.netloc.endswith(":")
            or "?" in origin
            or "#" in origin
            or origin != origin.strip()
            or any(ord(char) <= 32 for char in origin)
        ):
            return False
        request_url = request.url
        if parsed.scheme.casefold() != request_url.scheme.casefold():
            return False
        request_host = request_url.hostname
        if not request_host or parsed.hostname.casefold() != request_host.casefold():
            return False
        request_port = request_url.port
        if request_port is None:
            request_port = 443 if request_url.scheme == "https" else 80
        origin_port = parsed.port
        if origin_port is None:
            origin_port = 443 if parsed.scheme == "https" else 80
        return (
            1 <= origin_port <= 65535
            and 1 <= request_port <= 65535
            and origin_port == request_port
        )
    except ValueError:
        return False


def _same_origin_api_request_allowed(request: Request) -> bool:
    """Allow same-origin browser API calls and local non-browser clients only."""
    fetch_site = request.headers.get("sec-fetch-site")
    if fetch_site:
        fetch_site = fetch_site.strip().casefold()
        if fetch_site != "same-origin":
            # "none" is only valid for safe, user-initiated navigations.
            if not (fetch_site == "none" and request.method in {"GET", "HEAD", "OPTIONS"}):
                return False
    origin = request.headers.get("origin")
    if origin is not None and not _origin_matches_request(request, origin):
        return False
    return True


@app.middleware("http")
async def enforce_loopback_only(request, call_next):
    """Require both a loopback peer and a local Host to block DNS-rebinding access."""
    client = request.client
    if client is None:
        return JSONResponse(
            status_code=403,
            content={"detail": "This application is available from localhost only."},
        )
    try:
        peer = ipaddress.ip_address(client.host)
    except ValueError:
        # Starlette's in-process TestClient uses this synthetic peer name; real
        # TCP peers are IP literals. Do not accept arbitrary non-IP peer values.
        if client.host != "testclient":
            return JSONResponse(
                status_code=403,
                content={"detail": "This application is available from localhost only."},
            )
    else:
        if not peer.is_loopback:
            return JSONResponse(
                status_code=403,
                content={"detail": "This application is available from localhost only."},
            )

    try:
        host = request.url.hostname
    except ValueError:
        host = None
    allowed_hosts = {"localhost", "127.0.0.1", "::1"}
    # Starlette TestClient exposes a synthetic server tuple; a real TCP server
    # reports its bound IP address, not this test-only hostname.
    server = request.scope.get("server")
    if (
        isinstance(server, (tuple, list))
        and server
        and server[0] == "testserver"
        and host == "testserver"
    ):
        allowed_hosts.add("testserver")
    if not isinstance(host, str) or host.casefold() not in allowed_hosts:
        return JSONResponse(
            status_code=403,
            content={"detail": "This application is available from localhost only."},
        )

    # Loopback + Host checks prevent remote access and DNS rebinding, but do not
    # prevent a hostile website from submitting simple cross-origin POST forms
    # to localhost. Protect every API route, including GET APIs with side effects.
    if (
        request.url.path.startswith("/api/")
        and not _same_origin_api_request_allowed(request)
    ):
        return JSONResponse(
            status_code=403,
            content={
                "detail": "Cross-origin requests are not allowed for the local API.",
                "code": "cross_origin_api_request",
            },
        )
    return await call_next(request)


@app.middleware("http")
async def add_local_security_headers(request, call_next):
    """Prevent clickjacking of the local dashboard and API responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'")
    return response


STATIC_DIR = Path(__file__).parent / "static"
AUTONOMOUS_ENGINEERING_UI_DIR = Path(__file__).parent / "modules" / "autonomous_engineering" / "assets" / "ui"
LEARNING_UI_DIR = Path(__file__).parent / "modules" / "learning" / "assets" / "ui"

# Module-owned UI bundles are mounted before the generic Host static directory.
# A module's browser assets are never loaded from another module's directory.
app.mount(
    "/static/autonomous-engineering",
    StaticFiles(directory=AUTONOMOUS_ENGINEERING_UI_DIR),
    name="autonomous-engineering-ui",
)
app.mount(
    "/static/learning",
    StaticFiles(directory=LEARNING_UI_DIR),
    name="learning-ui",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/autonomous-engineering", include_in_schema=False, dependencies=[Depends(require_loopback_client)])
def autonomous_engineering_page() -> FileResponse:
    """Serve the local Autonomous Engineering module-owned UI."""
    return FileResponse(AUTONOMOUS_ENGINEERING_UI_DIR / "index.html", media_type="text/html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> FileResponse:
    """Serve the local app icon so browsers do not log a missing favicon."""
    return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/vnd.microsoft.icon")

_startup_storage_error: str | None = None


def _maintain_ai_learning_maintenance() -> None:
    """Run the remaining AI Learning orphan-recovery maintenance."""
    if ai_learning_config.is_enabled():
        try:
            # A read-only preflight avoids lease claims and queue dispatch while idle.
            # The full recovery path runs only for due queued work or an orphaned run.
            if ai_learning_browser_automation.watchdog_has_work():
                ai_learning_browser_automation.recover_orphaned_runs()
        except Exception:
            logger.exception("Orphaned AI-learning run recovery failed; it will retry next interval.")


def _maintain_ai_learning_runtime() -> None:
    try:
        _maintain_ai_learning_maintenance()
    except Exception:
        logger.exception("AI Learning maintenance failed; it will retry next interval.")


async def _ai_learning_maintenance_loop(interval_seconds: float = 60.0) -> None:
    """Run remaining AI Learning orphan recovery until lifespan shutdown."""
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await run_in_threadpool(_maintain_ai_learning_runtime)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("AI Learning maintenance cycle failed unexpectedly.")


def startup() -> None:
    global _startup_storage_error
    _startup_storage_error = None
    try:
        db.init_databases()
        # AI Learning receives serializable settings only after the Host settings DB is initialized.
        ai_learning_service.configure_from_host_settings()
        # Chat owns its private conversation store and imports legacy rows after Host DB migrations.
        chat_history.configure()
        # Pass plain settings data; LLM Runtime owns its hardware and telemetry adapters.
        runtime_settings = db.get_settings()
        # Autonomous Engineering's module-owned HTTP client reads the same
        # serializable endpoint configuration; no Host callable is injected.
        os.environ["OLLAMA_BASE_URL"] = str(
            runtime_settings.get("ollama_base_url") or defaults.ollama_base_url
        )
        ollama.configure_runtime(settings=runtime_settings)
        # Learning owns its private candidate store; copy legacy records once and verify them before use.
        migrate_legacy_chat_candidates(defaults.learning_db_path)
        # Task Runtime owns a separate SQLite database; initialize its schema
        # through the module API before any Host worker can claim queued tasks.
        task_manager.initialize_task_store()
        # Experience owns its private SQLite store; initialize it before
        # any Learning worker can report a lease-fenced failure warning.
        experience_service.init_experience_tables()
        browser_learning.recover_interrupted_courses()
        browser_learning.dispatch_next_course()
    except UntrackedSchemaError:
        # Fail closed for data mutations, but keep the local UI and health endpoint
        # available so the operator gets a useful recovery instruction instead of
        # a browser-level "Failed to fetch". No migration or repair is attempted.
        _startup_storage_error = "untracked_storage_schema"
        logger.exception(
            "Startup blocked by an unrecognized SQLite schema; databases were not repaired."
        )
        return
    try:
        # Host passes only primitive endpoint/database configuration. The module
        # owns all Task Runtime, Research and Cloud Quota HTTP clients.
        os.environ.setdefault("CLOUD_RESOURCES_DB_PATH", str(defaults.cloud_resources_db_path))
        os.environ.setdefault(
            "TASK_RUNTIME_API_BASE_URL",
            os.environ.get("TASK_RUNTIME_MODULES_BASE_URL", "http://127.0.0.1:8000"),
        )
        if not os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip():
            os.environ["KNOWLEDGE_API_BASE_URL"] = "http://127.0.0.1:8000"
        os.environ.setdefault(
            "CLOUD_RESOURCES_RESEARCH_API_BASE_URL",
            os.environ.get("RESEARCH_API_BASE_URL", "http://127.0.0.1:8000"),
        )
        os.environ.setdefault(
            "CLOUD_RESOURCES_CLOUD_QUOTA_API_BASE_URL",
            os.environ.get("CLOUD_QUOTA_API_BASE_URL", "http://127.0.0.1:8000"),
        )
        cloud_resources.initialize_store()
        cloud_resources.ensure_daily_discovery_scheduled()
    except Exception:
        # Cloud discovery is an optional subsystem; storage/network failures must not
        # prevent the local chat and learning runtime from starting.
        logger.exception("Cloud resource discovery could not be initialized or scheduled.")
    # Repair the crash window between creating a learning record and enqueueing it.
    # A storage-level reconciliation failure is logged and retried by the
    # Learning-owned maintenance lifecycle; it must not block unrelated startup.
    try:
        reconcile_queued_learning_tasks()
    except Exception:
        logger.exception(
            "Startup learning-task reconciliation failed; Learning module maintenance will retry."
        )
    # Recover only explicit, persisted AI-learning runs. This never auto-generates
    # new topics/lessons and respects the durable global pause flag.
    if ai_learning_config.is_enabled():
        # Recover only explicit persisted work at startup. Playwright/Chrome are
        # initialized lazily by the first real capture, not just because the
        # optional AI-learning feature is enabled.
        try:
            ai_learning_browser_automation.recover_pending_runs()
        except Exception:
            logger.exception("AI-learning persisted queue recovery failed; the dashboard remains available.")
    # Sandbox owns its cleanup scheduler; Host only selects the embedded or external owner.
    try:
        maintenance_mode = os.environ.get("SANDBOX_MAINTENANCE_MODE", "embedded").strip().casefold()
        if maintenance_mode not in {"embedded", "external"}:
            raise ValueError("SANDBOX_MAINTENANCE_MODE must be 'embedded' or 'external'.")
        if maintenance_mode == "embedded":
            sandbox_module.start_maintenance()
    except Exception:
        logger.exception("Sandbox module maintenance could not be started.")

    # Learning owns periodic queue reconciliation, curriculum release watch,
    # and browser-course recovery/dispatch. The first periodic pass waits one interval
    # because startup already performs one-time recovery before the HTTP server is live.
    try:
        learning_module.start_maintenance()
    except Exception:
        logger.exception("Learning module maintenance could not be started.")

    # Knowledge owns factual freshness scheduling; Host only composes its lifecycle.
    try:
        knowledge_module.start_maintenance()
    except Exception:
        logger.exception("Knowledge module maintenance could not be started.")

    if workers_running():
        backup_scheduler.start_backup_scheduler()
        return

    settings = db.get_settings()
    chat_handlers = discover_task_handlers(module_names={"research"})
    learning_handlers = discover_task_handlers(module_names={"learning"})
    programming_handlers: dict[str, Any] = discover_task_handlers(module_names={"programming"})
    system_handlers = discover_task_handlers(module_names={"cloud_resources"})
    engineering_handlers = discover_task_handlers(module_names={"autonomous_engineering"})
    programming_handlers.update(discover_task_handlers(module_names={"sandbox"}))
    programming_handlers.update(discover_task_handlers(module_names={"knowledge"}))
    programming_handlers.update(discover_task_handlers(module_names={"experience"}))

    # External mode lets the dedicated Task Runtime process own all worker threads.
    # Embedded mode remains the backwards-compatible default until deployments opt in.
    if os.environ.get("TASK_RUNTIME_WORKER_MODE", "embedded").strip().casefold() != "external":
        worker_lanes: list[dict[str, Any]] = []
        if chat_handlers:
            worker_lanes.append({
                "handlers": chat_handlers,
                "worker_count": max(1, min(8, int(settings.get("chat_max_concurrent_jobs", 1)))),
                "worker_prefix": "chat-worker",
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
        if learning_handlers:
            worker_lanes.append({
                "handlers": learning_handlers,
                "worker_count": max(1, min(8, int(settings.get("learning_max_concurrent_jobs", 1)))),
                "worker_prefix": "learning-worker",
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
        if system_handlers:
            worker_lanes.append({
                "handlers": system_handlers,
                "worker_count": 1,
                "worker_prefix": "system-worker",
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
        if engineering_handlers:
            worker_lanes.append({
                "handlers": engineering_handlers,
                "worker_count": 1,
                "worker_prefix": "autonomous-engineering-worker",
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
        if programming_handlers:
            worker_lanes.append({
                "handlers": programming_handlers,
                "worker_count": max(1, min(8, int(settings.get("programming_max_concurrent_jobs", 1)))),
                "worker_prefix": "programming-worker",
                "poll_interval": 0.5,
                "lease_seconds": 300,
                "restrict_task_types": True,
            })
        if worker_lanes:
            start_worker_lanes(worker_lanes)

    backup_scheduler.start_backup_scheduler()

def shutdown() -> None:
    # Signal the AI-learning browser worker before stopping other runtimes so
    # a graceful server shutdown cannot keep reopening Chrome in the background.
    try:
        ai_learning_browser_automation.stop_browser_automation()
    except Exception:
        logger.exception("AI-learning browser automation did not stop cleanly.")
    try:
        if not knowledge_module.stop_maintenance(timeout=5.0):
            logger.warning("Knowledge module maintenance did not stop before the Host shutdown deadline.")
    except Exception:
        logger.exception("Knowledge module maintenance did not stop cleanly.")
    try:
        if not learning_module.stop_maintenance(timeout=5.0):
            logger.warning("Learning module maintenance did not stop before the Host shutdown deadline.")
    except Exception:
        logger.exception("Learning module maintenance did not stop cleanly.")
    try:
        if not sandbox_module.stop_maintenance(timeout=5.0):
            logger.warning("Sandbox module maintenance did not stop before the Host shutdown deadline.")
    except Exception:
        logger.exception("Sandbox module maintenance did not stop cleanly.")
    backup_scheduler.stop_backup_scheduler(timeout=5.0)
    if not stop_workers(timeout=10.0):
        logger.warning("One or more module-owned Task Runtime worker lanes did not stop before the shutdown deadline.")

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


_DASHBOARD_PAGE_IDS = {
    "storage-health-section",
    "chat-section",
    "learning-section",
    "learning-paths-section",
    "knowledge-section",
    "task-manager-section",
    "experience-memory-section",
    "cloud-resources-section",
    "cloud-plan-section",
    "kaggle-quota-section",
    "oci-limits-section",
    "sandbox-section",
    "self-improvement-section",
    "settings-section",
}


@app.get("/page/{page_id}", include_in_schema=False)
def dashboard_section_page(page_id: str) -> FileResponse:
    """Serve the shared dashboard shell for one allowlisted, separately addressable section."""
    if page_id not in _DASHBOARD_PAGE_IDS:
        raise HTTPException(status_code=404, detail="Dashboard page not found.")
    return FileResponse(STATIC_DIR / "index.html")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=30)

class SettingsPatch(BaseModel):
    values: dict[str, Any]
    temporary: StrictBool = False

class LearningCurriculumRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    batch_size: StrictInt = Field(default=24, ge=8, le=40)
    # Backward-compatible alias for older clients; this never caps total course size.
    max_topics: StrictInt | None = Field(default=None, ge=8, le=40)
    source_text: str | None = Field(default=None, max_length=500)

    model_config = ConfigDict(extra="forbid")


class BrowserLearningRequest(BaseModel):
    topic: str = Field(min_length=1, max_length=300)
    cdp_url: str = Field(default="http://127.0.0.1:9222", min_length=1, max_length=200)
    max_lessons: StrictInt = Field(default=20, ge=1, le=40)

    model_config = ConfigDict(extra="forbid")

class LearningEscalationResolveRequest(BaseModel):
    status: Literal["reviewed", "dismissed"]
    review_note: str = Field(default="", max_length=2000)

    model_config = ConfigDict(extra="forbid")

class AssessmentSubmission(BaseModel):
    answers: list[str] = Field(min_length=1, max_length=3)
    idempotency_key: str | None = Field(
        default=None,
        min_length=16,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )

class SemanticAssessmentReviewRequest(BaseModel):
    confirm: StrictBool

    model_config = ConfigDict(extra="forbid")

class SpacedRepetitionRequest(BaseModel):
    rating: StrictInt = Field(ge=0, le=5)

    model_config = ConfigDict(extra="forbid")

class CurriculumEnrollment(BaseModel):
    slug: str = Field(min_length=1, max_length=100)

class LessonReviewSubmission(BaseModel):
    outcomes: list[str] = Field(min_length=1, max_length=5)
    value_rating: StrictInt = Field(ge=1, le=5)
    takeaway: str = Field(default="", max_length=3000)
    issues: str = Field(default="", max_length=3000)

class LessonIssueReportRequest(BaseModel):
    issue_report: str = Field(min_length=1, max_length=5000)

    model_config = ConfigDict(extra="forbid")

class PathTopicProgress(BaseModel):
    status: str = Field(min_length=1, max_length=30)
    latest_score: StrictInt | StrictFloat | None = Field(default=None, ge=0, le=100)

@app.get("/api/learning/operational-metrics", dependencies=[Depends(require_loopback_client)])
def learning_operational_metrics() -> dict[str, Any]:
    """Expose durable failure rates, budget pressure, and explicit release guardrails."""
    if _startup_storage_error:
        raise HTTPException(status_code=503, detail="Learning storage is blocked pending reviewed recovery.")
    try:
        with db.learning_connection() as connection:
            return collect_learning_operational_metrics(connection)
    except (OSError, sqlite3.Error, KeyError) as exc:
        logger.warning("Learning operational metrics unavailable (%s)", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Learning operational metrics are temporarily unavailable.") from exc


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    if _startup_storage_error:
        return {
            "status": "degraded",
            "reason": _startup_storage_error,
            "storage": {"status": "blocked", "mutations_enabled": False},
            "message": (
                "An existing SQLite schema needs a reviewed recovery path. "
                "No migration or repair was attempted."
            ),
            "recovery_command": (
                "python scripts/inspect_sqlite_schema.py <database-path> "
                "--kind learning --output <report-path>"
            ),
        }
    hardware = detect_hardware()
    settings = db.get_settings()
    configured_paths = (
        defaults.settings_db_path,
        defaults.learning_db_path,
        defaults.cloud_resources_db_path,
    )
    return {
        "status": "ok",
        "ollama": ollama.health(),
        "hardware": hardware,
        "runtime_limits": runtime_limits(settings, hardware),
        "storage": {
            "settings_database_configured": bool(configured_paths[0]),
            "learning_database_configured": bool(configured_paths[1]),
            "cloud_resources_database_configured": bool(configured_paths[2]),
            "separate": len(set(configured_paths)) == 3,
        },
    }


@app.get("/api/health/storage", dependencies=[Depends(require_loopback_client)])
def api_storage_health() -> dict[str, Any]:
    """Read-only local diagnostics; never migrate, repair, or expose database paths."""
    return storage_health.check_storage_health()

@app.get("/api/models")
def models() -> dict[str, Any]:
    try:
        return {"models": ollama.list_models()}
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/model-details")
def model_details(
    name: str = Query(min_length=1, max_length=200),
    context_tokens: int | None = Query(default=None, gt=0),
) -> dict[str, Any]:
    try:
        return ollama.model_details(name, context_tokens)
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/hardware/diagnostics")
def hardware_diagnostics(
    model: str | None = Query(default=None, max_length=200),
    context_tokens: int | None = Query(default=None, gt=0),
    purpose: Literal["chat", "learning", "programming"] = "chat",
) -> dict[str, Any]:
    try:
        return ollama.runtime_diagnostics(
            model.strip() if isinstance(model, str) and model.strip() else None,
            context_tokens,
            purpose,
        )
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/chat")
def chat(request: ChatRequest) -> dict[str, str]:
    chat_limit = int(db.get_settings().get("chat_source_max_chars", 12000))
    if len(request.message) > chat_limit:
        raise HTTPException(status_code=422, detail=f"message exceeds the configured chat input limit of {chat_limit} characters.")
    try:
        if ai_learning_config.retrieval_is_enabled() and chat_research.should_use_research(request.message):
            try:
                knowledge_context = ai_learning_integration.retrieve_context(request.message)
            except Exception as retrieval_error:
                # Optional local knowledge must never make the established chat path unavailable.
                logger.warning("Optional AI-learning retrieval failed (%s)", type(retrieval_error).__name__)
                knowledge_context = []
            if knowledge_context:
                return {"reply": chat_research.answer(
                    request.message, request.history, knowledge_context=knowledge_context
                )}
        return {"reply": chat_research.answer(request.message, request.history)}
    except ollama.OllamaError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    return db.get_settings()

@app.patch("/api/settings")
def patch_settings(request: SettingsPatch) -> dict[str, Any]:
    values = dict(request.values)
    if "ollama_base_url" in values:
        try:
            values["ollama_base_url"] = ollama.normalize_base_url(values["ollama_base_url"])
        except ollama.OllamaError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if "gpu_enabled" in values and not isinstance(values["gpu_enabled"], bool):
        raise HTTPException(status_code=422, detail="gpu_enabled must be a boolean.")
    keep_alive_values = {"auto", "0", "1m", "5m", "10m", "30m"}
    for purpose in ("chat", "learning", "programming"):
        key = f"{purpose}_model_keep_alive"
        if key in values and (not isinstance(values[key], str) or values[key] not in keep_alive_values):
            raise HTTPException(status_code=422, detail=f"{key} must be one of: auto, 0, 1m, 5m, 10m, 30m.")
    for purpose in ("chat", "research_plan", "learning", "programming", "factual_review", "embedding"):
        provider_key = f"{purpose}_llm_provider"
        base_url_key = f"{purpose}_llm_base_url"
        api_key_env_key = f"{purpose}_llm_api_key_env"
        if provider_key in values and (
            not isinstance(values[provider_key], str)
            or values[provider_key] not in {"ollama", "openai_compatible"}
        ):
            raise HTTPException(status_code=422, detail=f"{provider_key} must be ollama or openai_compatible.")
        effective_provider = values.get(provider_key, db.get_settings().get(provider_key, "ollama"))
        if effective_provider == "openai_compatible" and (
            base_url_key in values or provider_key in values
        ):
            try:
                values[base_url_key] = ollama.normalize_openai_compatible_base_url(
                    values.get(base_url_key, db.get_settings().get(base_url_key, "https://api.openai.com/v1"))
                )
            except ollama.OllamaError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        if api_key_env_key in values:
            env_name = values[api_key_env_key]
            if not isinstance(env_name, str) or (env_name and not re.fullmatch(r"[A-Z][A-Z0-9_]{0,127}", env_name)):
                raise HTTPException(status_code=422, detail=f"{api_key_env_key} must be an environment variable name, not an API key.")
    numeric_ranges = [
        ("ollama_timeout_seconds", 5, 600), ("ollama_num_ctx", 1, None),
        ("ollama_num_thread", 0, 64),
        ("cpu_resource_limit_percent", 10, 95),
        ("ram_resource_limit_percent", 10, 95),
        ("gpu_resource_limit_percent", 10, 95),
        ("ram_budget_max_gb", 1, 25),
        ("ram_safety_reserve_gb", 1, 8),
    ]
    for prefix in ("chat", "learning", "programming"):
        numeric_ranges.extend([
            (f"{prefix}_ollama_timeout_seconds", 5, 600),
            (f"{prefix}_ollama_num_ctx", 1, None),
            (f"{prefix}_ollama_num_thread", 0, 64),
            (f"{prefix}_max_concurrent_jobs", 1, 8),
        ])
    numeric_ranges.extend([
        ("chat_source_max_chars", 1000, 12000),
        ("learning_source_max_chars", 1000, 100000),
        ("programming_source_max_chars", 1000, 65536),
    ])
    for key, low, high in numeric_ranges:
        if key in values:
            raw_value = values[key]
            if isinstance(raw_value, bool) or not isinstance(raw_value, int):
                raise HTTPException(status_code=422, detail=f"{key} must be an integer.")
            if raw_value < low or (high is not None and raw_value > high):
                bound = f"at least {low}" if high is None else f"between {low} and {high}"
                raise HTTPException(status_code=422, detail=f"{key} must be {bound}.")
    # Context limits are model-specific. Context edits require verifiable metadata;
    # manual model-name changes remain compatible when the existing context is unchanged.
    current_settings = db.get_settings()
    context_profiles = {
        "chat_ollama_num_ctx": "chat_ollama_model",
        "learning_ollama_num_ctx": "learning_ollama_model",
        "programming_ollama_num_ctx": "programming_ollama_model",
    }
    model_metadata_cache: dict[str, dict[str, Any]] = {}
    for context_key, model_key in context_profiles.items():
        generic_chat_change = model_key == "chat_ollama_model" and (
            "ollama_model" in values or "ollama_num_ctx" in values
        )
        purpose = model_key.removesuffix("_ollama_model")
        selected_provider = values.get(
            f"{purpose}_llm_provider",
            current_settings.get(f"{purpose}_llm_provider", "ollama"),
        )
        if selected_provider == "openai_compatible":
            # Context limits for compatible endpoints are user-configured; the
            # remote server may not expose Ollama model metadata.
            continue
        provider_changed = (
            f"{purpose}_llm_provider" in values
            and values[f"{purpose}_llm_provider"] != current_settings.get(f"{purpose}_llm_provider", "ollama")
        )
        if context_key not in values and model_key not in values and not generic_chat_change and not provider_changed:
            continue
        context_value = values.get(
            context_key,
            values.get("ollama_num_ctx", current_settings.get(context_key)),
        )
        model_name = values.get(model_key)
        if not isinstance(model_name, str) or not model_name.strip():
            model_name = (
                values.get("ollama_model") or current_settings.get(model_key) or current_settings.get("ollama_model")
                if model_key == "chat_ollama_model"
                else current_settings.get(model_key)
            )
        existing_model = current_settings.get(model_key) or current_settings.get("ollama_model")
        existing_context = current_settings.get(context_key, current_settings.get("ollama_num_ctx"))
        context_changed = context_value != existing_context
        model_changed = model_name != existing_model
        # Unchanged profiles do not need an Ollama round-trip. Manual model names
        # remain saveable when context is unchanged; a context edit requires verifiable
        # model metadata, and a known model limit is enforced even on model-only edits.
        if not context_changed and not model_changed and not provider_changed:
            continue
        if not isinstance(model_name, str) or not model_name.strip():
            if context_changed:
                raise HTTPException(status_code=422, detail=f"{context_key} requires a selected Ollama model.")
            continue
        try:
            metadata = model_metadata_cache.get(model_name.strip())
            if metadata is None:
                metadata = ollama.model_details(model_name.strip())
                model_metadata_cache[model_name.strip()] = metadata
        except ollama.OllamaError as exc:
            if context_changed:
                raise HTTPException(
                    status_code=422,
                    detail=f"Cannot verify the maximum context for {model_name}: {exc}",
                ) from exc
            continue
        maximum = metadata.get("maximum_context_tokens")
        explicit_context = context_key in values or (generic_chat_change and "ollama_num_ctx" in values)
        if not isinstance(maximum, int) or isinstance(maximum, bool) or maximum <= 0:
            if context_changed:
                raise HTTPException(
                    status_code=422,
                    detail=f"Maximum context metadata is unavailable for {model_name}; context cannot be safely validated.",
                )
            continue
        if model_changed and not explicit_context:
            recommended = metadata.get("recommended_context_tokens")
            if (
                isinstance(recommended, int)
                and not isinstance(recommended, bool)
                and 0 < recommended <= maximum
            ):
                context_value = recommended
                values[context_key] = context_value
                if model_key == "chat_ollama_model":
                    values["ollama_num_ctx"] = context_value

        # Enforce the model's declared maximum before requiring memory telemetry.
        # This keeps an over-model request deterministic even if RAM/KV metadata
        # is incomplete, while still failing closed for an in-range unsafe request.
        if isinstance(context_value, int) and not isinstance(context_value, bool) and context_value > maximum:
            raise HTTPException(
                status_code=422,
                detail=f"{context_key} cannot exceed {maximum} tokens supported by {model_name}.",
            )

        if context_changed:
            hardware_safe_context = metadata.get("recommended_context_tokens")
            if (
                not isinstance(hardware_safe_context, int)
                or isinstance(hardware_safe_context, bool)
                or hardware_safe_context <= 0
                or hardware_safe_context > maximum
            ):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f"A hardware-safe context cannot be calculated for {model_name}; "
                        "verify model weights, KV-cache metadata, and available RAM first."
                    ),
                )
            if isinstance(context_value, int) and context_value > hardware_safe_context:
                context_value = hardware_safe_context
                values[context_key] = context_value
                if model_key == "chat_ollama_model":
                    values["ollama_num_ctx"] = context_value
    for key in ("ollama_model", "ollama_embedding_model", "chat_ollama_model", "research_plan_ollama_model", "learning_ollama_model", "programming_ollama_model"):
        if key in values and (
            not isinstance(values[key], str) or not values[key].strip() or len(values[key]) > 200
        ):
            raise HTTPException(status_code=422, detail=f"{key} must be a non-empty string of at most 200 characters.")
    if "learning_model_cost_profiles" in values and not isinstance(
        values["learning_model_cost_profiles"], dict
    ):
        raise HTTPException(status_code=422, detail="learning_model_cost_profiles must be a JSON object.")
    if "learning_model_minimum_quality_score" in values:
        quality = values["learning_model_minimum_quality_score"]
        if (
            isinstance(quality, bool)
            or not isinstance(quality, (int, float))
            or not 0 <= quality <= 1
            or not math.isfinite(quality)
        ):
            raise HTTPException(
                status_code=422,
                detail="learning_model_minimum_quality_score must be a finite number between 0 and 1.",
            )
        values["learning_model_minimum_quality_score"] = float(quality)
    if "learning_task_budget_microusd" in values:
        budget = values["learning_task_budget_microusd"]
        if budget is not None and (
            isinstance(budget, bool)
            or not isinstance(budget, int)
            or not 0 <= budget <= 9007199254740991
        ):
            raise HTTPException(
                status_code=422,
                detail="learning_task_budget_microusd must be null or a non-negative safe integer.",
            )
    try:
        if request.temporary:
            return db.update_runtime_settings(values)
        return db.update_settings(values)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/api/learning/curricula")
def learning_curricula() -> dict[str, Any]:
    return {"curricula": curricula.list_curricula()}


@app.get("/api/learning/curricula/{slug}")
def learning_curriculum(slug: str) -> dict[str, Any]:
    result = curricula.get_curriculum(slug)
    if result is None:
        raise HTTPException(status_code=404, detail="Learning curriculum not found.")
    return result


@app.post("/api/learning/courses", status_code=202)
def create_researched_learning_course(request: LearningCurriculumRequest) -> dict[str, Any]:
    try:
        task = learning_curriculum_tasks.enqueue_curriculum_task(
            request.topic,
            batch_size=request.batch_size if request.max_topics is None else request.max_topics,
            source_text=request.source_text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "task_id": task["id"],
        "status": task["status"],
        "task_type": task["task_type"],
        "message": "پژوهش وب و ساخت فهرست سرفصل‌ها در صف پایدار ثبت شد.",
    }


@app.get("/api/learning/jobs")
def learning_jobs(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"jobs": learning.list_jobs(limit)}


@app.get("/api/learning/courses/tasks/{task_id}")
def researched_learning_course_task(task_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    task = task_manager.get_task(task_id)
    if task is None or task.get("task_type") != learning_curriculum_tasks.CURRICULUM_TASK_TYPE:
        raise HTTPException(status_code=404, detail="Researched learning course task not found.")
    checkpoint = task.get("checkpoint") if isinstance(task.get("checkpoint"), dict) else {}
    sources = checkpoint.get("sources") if isinstance(checkpoint.get("sources"), list) else []
    return {
        "id": task["id"],
        "status": task["status"],
        "result": task.get("result"),
        "error": task.get("error"),
        "attempts": task.get("attempts"),
        "progress": {
            "phase": checkpoint.get("phase", "queued"),
            "source_count": len(sources),
        },
        "created_at": task.get("created_at"),
        "updated_at": task.get("updated_at"),
    }


@app.post("/api/learning/browser/courses", status_code=202)
def create_browser_learning_course(request: BrowserLearningRequest, background_tasks: BackgroundTasks) -> dict[str, Any]:
    try:
        course = browser_learning.create_course(request.topic, request.cdp_url, request.max_lessons)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except browser_learning.BrowserLearningError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    background_tasks.add_task(browser_learning.dispatch_next_course)
    return course


@app.get("/api/learning/browser/courses")
def list_browser_learning_courses(limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
    return {"courses": browser_learning.list_courses(limit)}


@app.get("/api/learning/browser/courses/{course_id}")
def get_browser_learning_course(course_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return browser_learning.get_course(course_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Browser learning course not found.") from exc


@app.post("/api/learning/browser/courses/{course_id}/retry", status_code=202)
def retry_browser_learning_course(course_id: Annotated[int, ApiPath(ge=1)], background_tasks: BackgroundTasks) -> dict[str, Any]:
    try:
        course = browser_learning.retry_course(course_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Browser learning course not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    background_tasks.add_task(browser_learning.dispatch_next_course)
    return course


@app.get("/api/learning/escalations")
def learning_escalations(
    status: Literal["pending", "reviewed", "dismissed"] = "pending",
    limit: int = Query(default=50, ge=1, le=200),
) -> dict[str, Any]:
    try:
        items = list_learning_escalations(status=status, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"escalations": items, "count": len(items), "status": status}


@app.patch("/api/learning/escalations/{escalation_id}")
def update_learning_escalation(
    escalation_id: Annotated[int, ApiPath(ge=1)],
    request: LearningEscalationResolveRequest,
) -> dict[str, Any]:
    try:
        item = resolve_learning_escalation(
            escalation_id, request.status, request.review_note
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning escalation not found.") from exc
    except ValueError as exc:
        status_code = 409 if "already been resolved" in str(exc) else 422
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return {"escalation": item}

# Backward-compatible status endpoints used by older local UI clients.
@app.get("/learning/status", include_in_schema=False)
def legacy_learning_status() -> dict[str, Any]:
    with db.learning_connection() as conn:
        rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM learning_jobs GROUP BY status"
        ).fetchall()
        knowledge_count = conn.execute("SELECT COUNT(*) AS count FROM knowledge_items").fetchone()["count"]
        unverified_count = conn.execute(
            "SELECT COUNT(*) AS count FROM knowledge_items WHERE status='unverified'"
        ).fetchone()["count"]
    counts = {row["status"]: row["count"] for row in rows}
    return {
        "status": "ok",
        "jobs": {
            "total": sum(counts.values()),
            "queued": counts.get("queued", 0),
            "running": counts.get("running", 0),
            "completed": counts.get("completed", 0),
            "rejected": counts.get("rejected", 0),
            "failed": counts.get("failed", 0),
        },
        "knowledge": {"total": knowledge_count, "unverified": unverified_count},
        "web_learning": "not_implemented",
        "independent_verification": "not_implemented",
    }


@app.get("/learning/active", include_in_schema=False)
def legacy_active_learning() -> dict[str, Any]:
    with db.learning_connection() as conn:
        ids = [
            row["id"] for row in conn.execute(
                "SELECT id FROM learning_jobs WHERE status IN ('queued', 'running') ORDER BY id"
            ).fetchall()
        ]
    jobs = [learning.get_job(job_id) for job_id in ids]
    return {"count": len(jobs), "jobs": jobs}


@app.get("/scheduler/status", include_in_schema=False)
def legacy_scheduler_status() -> dict[str, Any]:
    # Report the actual implementation state rather than pretending a scheduler exists.
    return {
        "enabled": False,
        "status": "not_implemented",
        "message": "زمان‌بندی خودکار یادگیری هنوز پیاده‌سازی نشده است.",
    }


@app.get("/api/knowledge")
def knowledge_items(limit: int = Query(default=100, ge=1, le=300)) -> dict[str, Any]:
    with db.learning_connection() as conn:
        rows = conn.execute(
            """SELECT id, topic, content, source_kind, version, status, job_id, created_at
               FROM knowledge_items ORDER BY id DESC LIMIT ?""",
            (max(1, min(300, limit)),),
        ).fetchall()
    return {"items": [dict(row) for row in rows]}

@app.get("/api/learning/paths")
def learning_paths() -> dict[str, Any]:
    return {"paths": learning.list_learning_paths()}


@app.post("/api/learning/paths", status_code=201)
def enroll_learning_path(request: CurriculumEnrollment) -> dict[str, Any]:
    try:
        return learning.enroll_curriculum(request.slug)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning curriculum not found.") from exc


@app.post("/api/learning/paths/{path_id}/sync")
def sync_learning_path(path_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.sync_curriculum_path(path_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path or curriculum not found.") from exc


@app.post("/api/learning/paths/{path_id}/start")
def start_learning_path(path_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.start_path_learning(path_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path not found.") from exc


@app.post("/api/learning/paths/{path_id}/stop")
def stop_learning_path(path_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.stop_path_learning(path_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path not found.") from exc


@app.post("/api/learning/paths/{path_id}/topics/{topic_id}/start")
def start_learning_path_topic(path_id: Annotated[int, ApiPath(ge=1)], topic_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.start_topic_learning(path_id, topic_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path or topic not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/learning/paths/{path_id}/topics/{topic_id}/regenerate", status_code=202)
def regenerate_learning_path_topic(path_id: Annotated[int, ApiPath(ge=1)], topic_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.regenerate_topic_learning(path_id, topic_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path or topic not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/learning/paths/{path_id}/topics/{topic_id}/stop")
def stop_learning_path_topic(path_id: Annotated[int, ApiPath(ge=1)], topic_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.stop_topic_learning(path_id, topic_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path or topic not found.") from exc


@app.patch("/api/learning/paths/{path_id}/topics/{topic_id}")
def update_learning_path_topic(path_id: Annotated[int, ApiPath(ge=1)], topic_id: Annotated[int, ApiPath(ge=1)], request: PathTopicProgress) -> dict[str, Any]:
    try:
        return learning.update_path_topic(path_id, topic_id, request.status, request.latest_score)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path or topic not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/learning/jobs/{job_id}/assessment")
def submit_learning_assessment(job_id: Annotated[int, ApiPath(ge=1)], request: AssessmentSubmission) -> dict[str, Any]:
    try:
        return learning.submit_assessment(job_id, request.answers, request.idempotency_key)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning job not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post(
    "/api/learning/jobs/{job_id}/assessment/{attempt_id}/semantic-review",
    dependencies=[Depends(require_loopback_client)],
)
def review_learning_assessment(
    job_id: Annotated[int, ApiPath(ge=1)],
    attempt_id: Annotated[int, ApiPath(ge=1)],
    request: SemanticAssessmentReviewRequest,
) -> dict[str, Any]:
    if request.confirm is not True:
        raise HTTPException(status_code=422, detail="Explicit confirmation for model-assisted review is required.")
    try:
        return assessment_review.review_assessment_attempt(job_id, attempt_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Assessment attempt not found for this learning job.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (ollama.OllamaError, RuntimeError) as exc:
        raise HTTPException(status_code=503, detail="Model-assisted assessment review is unavailable or invalid.") from exc


@app.get(
    "/api/learning/jobs/{job_id}/assessment/{attempt_id}/semantic-review",
    dependencies=[Depends(require_loopback_client)],
)
def get_learning_assessment_review(job_id: Annotated[int, ApiPath(ge=1)], attempt_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        result = assessment_review.get_assessment_review(job_id, attempt_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="No semantic review is stored for this attempt.")
    return {"job_id": job_id, "attempt_id": attempt_id, "semantic_review": result}


@app.get(
    "/api/learning/recommendations",
    dependencies=[Depends(require_loopback_client)],
)
def get_learning_recommendations(
    limit: int = Query(default=10, ge=1, le=50),
    path_id: int | None = Query(default=None, ge=1),
) -> dict[str, Any]:
    try:
        return learning_recommendations.get_learning_recommendations(
            limit=limit, path_id=path_id
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get(
    "/api/learning/reviews/due",
    dependencies=[Depends(require_loopback_client)],
)
def list_due_learning_reviews(limit: int = Query(default=50, ge=1, le=100)) -> dict[str, Any]:
    items = spaced_repetition.list_due_reviews(limit)
    return {"items": items, "count": len(items)}


@app.post(
    "/api/learning/paths/{path_id}/topics/{topic_id}/reviews",
    dependencies=[Depends(require_loopback_client)],
)
def record_learning_topic_review(
    path_id: Annotated[int, ApiPath(ge=1)],
    topic_id: Annotated[int, ApiPath(ge=1)],
    request: SpacedRepetitionRequest,
) -> dict[str, Any]:
    try:
        return spaced_repetition.record_review(path_id, topic_id, request.rating)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path topic not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get(
    "/api/learning/paths/{path_id}/topics/{topic_id}/reviews",
    dependencies=[Depends(require_loopback_client)],
)
def get_learning_topic_review_history(
    path_id: Annotated[int, ApiPath(ge=1)],
    topic_id: Annotated[int, ApiPath(ge=1)],
    limit: int = Query(default=30, ge=1, le=100),
) -> dict[str, Any]:
    try:
        return spaced_repetition.get_topic_review_history(path_id, topic_id, limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning path topic not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/learning/jobs/{job_id}/corrections", status_code=202)
def submit_learning_issue_report(
    job_id: Annotated[int, ApiPath(ge=1)], request: LessonIssueReportRequest
) -> dict[str, Any]:
    try:
        return learning.submit_lesson_issue(job_id, request.issue_report)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning job not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/learning/jobs/{job_id}/review")
def submit_learning_review(job_id: Annotated[int, ApiPath(ge=1)], request: LessonReviewSubmission) -> dict[str, Any]:
    try:
        return learning.submit_lesson_review(
            job_id, request.outcomes, request.value_rating, request.takeaway, request.issues
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning job not found.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/learning/jobs/{job_id}")
def learning_job(job_id: Annotated[int, ApiPath(ge=1)]) -> dict[str, Any]:
    try:
        return learning.get_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Learning job not found.") from exc
