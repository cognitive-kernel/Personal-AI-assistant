"""Settings validation and persistence for autonomous engineering."""

from __future__ import annotations

import json
import re
from typing import Any, Callable
from urllib.parse import urlsplit

from fastapi import HTTPException


def save_settings(
    payload: Any,
    *,
    model_pattern: Any,
    allowed_interval_hours: set[int] | frozenset[int],
    is_codex_context_variant: Callable[[str], bool],
    ollama_status: Callable[[str], dict[str, Any]],
    which: Callable[[str], str | None],
    run_command: Callable[..., Any],
    save_repository_variables: Callable[[str, tuple[tuple[str, str], ...]], None],
) -> dict[str, Any]:
    """Validate local model readiness, authenticate GitHub CLI, then persist settings."""
    model = payload.model.strip()
    if not model_pattern.fullmatch(model):
        raise HTTPException(status_code=422, detail="شناسهٔ مدل Ollama معتبر نیست.")
    if is_codex_context_variant(model):
        raise HTTPException(status_code=422, detail="این مدل نسخهٔ داخلی Context است؛ مدل اصلی Ollama را انتخاب کنید.")
    if payload.interval_hours not in allowed_interval_hours:
        raise HTTPException(status_code=422, detail="فاصلهٔ اجرا باید یکی از ۱، ۲، ۴، ۶، ۱۲ یا ۲۴ ساعت باشد.")
    if payload.execution_mode not in {"scheduled", "continuous"}:
        raise HTTPException(status_code=422, detail="حالت اجرا معتبر نیست.")
    local_model = ollama_status(model)
    if not local_model.get("online"):
        raise HTTPException(status_code=503, detail="سرویس Ollama محلی در دسترس نیست؛ مدل ذخیره نشد.")
    if not local_model.get("model_installed"):
        raise HTTPException(status_code=422, detail="مدل انتخاب‌شده در فهرست مدل‌های نصب‌شدهٔ Ollama وجود ندارد.")
    if not local_model.get("model_metadata_available"):
        raise HTTPException(status_code=422, detail="حداکثر Context مدل از metadata معتبر Ollama قابل تأیید نیست؛ مدل ذخیره نشد.")
    if not local_model.get("model_context_supported"):
        raise HTTPException(
            status_code=422,
            detail="با توجه به metadata مدل و حافظهٔ آزاد فعلی، ظرفیت امن Context قابل محاسبه نیست؛ تنظیمات ذخیره نشد.",
        )
    if not local_model.get("model_supports_tools"):
        raise HTTPException(status_code=422, detail="مدل انتخاب‌شده قابلیت tools را اعلام نکرده و برای Codex قابل استفاده نیست.")
    gh = which("gh")
    if not gh:
        raise HTTPException(status_code=503, detail="GitHub CLI نصب نشده است.")
    auth = run_command([gh, "auth", "status", "--hostname", "github.com"], timeout=8)
    if not auth or auth.returncode != 0:
        raise HTTPException(status_code=503, detail="GitHub CLI احراز هویت نشده است.")
    updates = (
        ("AUTONOMOUS_ENGINEERING_MODEL", model),
        ("AUTONOMOUS_ENGINEERING_INTERVAL_HOURS", str(payload.interval_hours)),
        ("AUTONOMOUS_ENGINEERING_MODE", payload.execution_mode),
    )
    save_repository_variables(gh, updates)
    return {
        "saved": True,
        "model": model,
        "interval_hours": payload.interval_hours,
        "execution_mode": payload.execution_mode,
        "message": "تنظیمات عامل در متغیرهای مخزن GitHub ذخیره شد.",
    }



def _github_cli(which: Callable[[str], str | None], run_command: Callable[..., Any]) -> str:
    gh = which("gh")
    if not gh:
        raise HTTPException(status_code=503, detail="GitHub CLI در دسترس نیست.")
    auth = run_command([gh, "auth", "status", "--hostname", "github.com"], timeout=8)
    if not auth or auth.returncode != 0:
        raise HTTPException(status_code=503, detail="GitHub CLI احراز هویت نشده است.")
    return gh


def _cloud_provider_snapshot(
    gh: str,
    *,
    repository: str,
    run_command: Callable[..., Any],
) -> tuple[dict[str, str], set[str]]:
    variables_result = run_command(
        [gh, "variable", "list", "--repo", repository, "--json", "name,value"],
        timeout=20,
    )
    if not variables_result or variables_result.returncode != 0:
        raise HTTPException(status_code=502, detail="خواندن تنظیمات ابری از GitHub ناموفق بود.")
    try:
        rows = json.loads(variables_result.stdout or "[]")
        variables = {
            str(item.get("name")): str(item.get("value", ""))
            for item in rows
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
    except (TypeError, ValueError):
        raise HTTPException(status_code=502, detail="پاسخ تنظیمات GitHub معتبر نیست.") from None

    secrets_result = run_command(
        [gh, "secret", "list", "--repo", repository, "--json", "name"],
        timeout=20,
    )
    if not secrets_result or secrets_result.returncode != 0:
        raise HTTPException(status_code=502, detail="بررسی وضعیت Secretهای GitHub ناموفق بود.")
    try:
        secret_rows = json.loads(secrets_result.stdout or "[]")
        secrets = {
            str(item.get("name"))
            for item in secret_rows
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        }
    except (TypeError, ValueError):
        raise HTTPException(status_code=502, detail="فهرست Secretهای GitHub معتبر نیست.") from None
    return variables, secrets


def get_cloud_provider_settings(
    *,
    which: Callable[[str], str | None],
    run_command: Callable[..., Any],
    repository: str,
) -> dict[str, Any]:
    """Read public cloud settings and only the presence—not value—of its API secret."""
    gh = _github_cli(which, run_command)
    variables, secrets = _cloud_provider_snapshot(
        gh, repository=repository, run_command=run_command
    )
    return {
        "provider": variables.get("AUTONOMOUS_ENGINEERING_PROVIDER", "ollama-local"),
        "base_url": variables.get("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL", "https://api.openai.com/v1"),
        "wire_api": variables.get("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API", "responses"),
        "model": variables.get("AUTONOMOUS_ENGINEERING_MODEL", ""),
        "context_length": variables.get("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "32768"),
        "api_key_configured": "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY" in secrets,
    }


def save_cloud_provider_settings(
    payload: Any,
    *,
    which: Callable[[str], str | None],
    run_command: Callable[..., Any],
    save_repository_variables: Callable[[str, tuple[tuple[str, str], ...]], None],
    repository: str,
) -> dict[str, Any]:
    """Persist cloud endpoint/model as repository variables and API key as a GitHub Secret."""
    base_url = payload.base_url.strip()
    parsed = urlsplit(base_url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise HTTPException(
            status_code=422,
            detail="نشانی سرویس ابری باید HTTPS و بدون نام کاربری، رمز، Query یا Fragment باشد.",
        )
    wire_api = payload.wire_api.strip().casefold()
    if wire_api not in {"responses", "chat"}:
        raise HTTPException(status_code=422, detail="نوع API باید responses یا chat باشد.")
    model = payload.model.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", model):
        raise HTTPException(status_code=422, detail="شناسهٔ مدل ابری معتبر نیست.")
    try:
        context_length = int(payload.context_length)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="طول Context باید عدد صحیح باشد.") from None
    if isinstance(payload.context_length, bool) or not 4096 <= context_length <= 1048576:
        raise HTTPException(status_code=422, detail="طول Context باید بین ۴۰۹۶ و ۱۰۴۸۵۷۶ توکن باشد.")

    api_key = payload.api_key.strip()
    if api_key and (len(api_key) < 8 or len(api_key) > 4096 or "\x00" in api_key):
        raise HTTPException(status_code=422, detail="کلید API خالی، نامعتبر یا بیش از حد طولانی است.")

    gh = _github_cli(which, run_command)
    _, existing_secrets = _cloud_provider_snapshot(
        gh, repository=repository, run_command=run_command
    )
    secret_name = "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY"
    if not api_key and secret_name not in existing_secrets:
        raise HTTPException(
            status_code=422,
            detail="برای اولین ذخیره، کلید API سرویس ابری الزامی است.",
        )

    save_repository_variables(
        gh,
        (
            ("AUTONOMOUS_ENGINEERING_PROVIDER", "openai-compatible"),
            ("AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL", base_url.rstrip("/")),
            ("AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API", wire_api),
            ("AUTONOMOUS_ENGINEERING_MODEL", model),
            ("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", str(context_length)),
        ),
    )
    if api_key:
        secret_result = run_command(
            [gh, "secret", "set", secret_name, "--repo", repository, "--body", "-"],
            timeout=30,
            input_text=api_key,
        )
        if not secret_result or secret_result.returncode != 0:
            raise HTTPException(
                status_code=502,
                detail="ذخیرهٔ امن کلید API در GitHub ناموفق بود؛ مقدار کلید در پاسخ یا لاگ بازگردانده نمی‌شود.",
            )
    return {
        "saved": True,
        "api_key_configured": True,
        "message": "تنظیمات تأمین‌کنندهٔ ابری ذخیره شد؛ کلید API فقط در GitHub Secrets نگهداری می‌شود.",
    }
