"""Application service for safe, explicitly staged native-state migration."""

from __future__ import annotations

import json

from fastapi import HTTPException


def stage_native_state_migration(
    *,
    native_state_enabled,
    authenticated_gh,
    run_command,
    repository,
    is_windows,
    machine_state_directory,
    github_api_json,
    require_all_remote_runs_idle,
):
    """Stage a verified non-destructive snapshot only after remote idle admission."""
    from .autonomous_engineering_native_config import discover_migration_paths
    from .autonomous_engineering_native_migration import stage_native_migration

    if not native_state_enabled():
        raise HTTPException(
            status_code=409,
            detail="ابتدا حالت بومی وضعیت را صریحاً انتخاب کنید.",
        )

    gh = authenticated_gh()

    def require_paused_and_idle():
        result = run_command(
            [
                gh, "variable", "get", "AUTONOMOUS_ENGINEERING_PAUSED",
                "--repo", repository(), "--json", "value",
            ],
            timeout=12,
        )
        try:
            paused = (
                result is not None
                and result.returncode == 0
                and json.loads(result.stdout).get("value") == "true"
            )
        except (ValueError, TypeError, AttributeError):
            paused = False

        if not paused:
            raise HTTPException(
                status_code=409,
                detail="قبل از آماده‌سازی مهاجرت، توقف ایمن GitHub باید تأیید شود.",
            )
        require_all_remote_runs_idle(
            gh,
            github_api_json=github_api_json,
        )

    try:
        source, target = discover_migration_paths(
            is_windows=is_windows(),
            machine_state=machine_state_directory,
        )
        return stage_native_migration(
            source,
            target,
            require_idle=require_paused_and_idle,
        )
    except (OSError, RuntimeError, ValueError, TimeoutError) as exc:
        raise HTTPException(
            status_code=409,
            detail="آماده‌سازی مهاجرت تأیید نشد؛ داده‌ها و مسیر قدیمی حفظ شدند.",
            headers={
                "X-Error-Code": "NATIVE_STATE_MIGRATION_BLOCKED",
                "X-Retryable": "false",
            },
        ) from exc
