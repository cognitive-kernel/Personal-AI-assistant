"""Cleanup policy and lock ordering for Engineering maintenance operations."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .autonomous_engineering_state_broker import StateBrokerConflict


_PROGRESS_CLEANUP_FILES = (
    "events.jsonl.tmp",
    "current.json.tmp",
    "history.jsonl.tmp",
    "scorecard-state.json.tmp",
    "scorecard-baseline.json.tmp",
)
RUNTIME_CLEANUP_FILES = (
    ".agent-request.json",
    ".agent-github-state.json",
    ".agent-progress.json",
)


def clean_temporary_files(
    *, broker_owns_cleanup: bool, shared_cleanup, state_directory, runtime_directory,
    durable_state_lock, checkpoint_store_lock,
) -> dict[str, Any]:
    removed = 0
    removed_bytes = 0
    failed_files: list[str] = []
    recovery = None

    def remove_temporary_files(directory: Path, names: tuple[str, ...]) -> None:
        nonlocal removed, removed_bytes
        for name in names:
            path = directory / name
            try:
                if not path.is_file() or path.is_symlink():
                    continue
                size = path.stat().st_size
                path.unlink()
                removed += 1
                removed_bytes += size
            except FileNotFoundError:
                continue
            except OSError:
                failed_files.append(str(path))

    if broker_owns_cleanup:
        try:
            result = shared_cleanup()
            recovery = result.get("recovery")
            removed = int(result.get("files_removed", 0))
            removed_bytes = int(result.get("bytes_removed", 0))
            failed_files.extend(str(item) for item in result.get("failed_files", []))
        except RuntimeError as exc:
            if isinstance(exc, StateBrokerConflict):
                blockers = ", ".join(exc.blockers)
                raise HTTPException(
                    status_code=409,
                    detail="وضعیت پایدار عامل هنوز تعیین‌تکلیف نشده است؛ پاک‌سازی انجام نشد: " + blockers,
                ) from exc
            raise HTTPException(
                status_code=503,
                detail=f"پاک‌سازی امن فضای مشترک ممکن نشد؛ وضعیت پایدار حفظ شد ({type(exc).__name__}).",
            ) from exc
    else:
        directory = state_directory()
        marker_names = (
            "pending-manual-task.txt",
            "pending-manual-task-owner.json",
            "pending-autonomous-pr.json",
            "pending-state-cleanup.json",
        )
        try:
            if directory.is_dir():
                with durable_state_lock(directory, timeout_seconds=2):
                    with checkpoint_store_lock(directory, timeout_seconds=2):
                        blockers = [name for name in marker_names if (directory / name).exists()]
                        if blockers:
                            raise HTTPException(
                                status_code=409,
                                detail="وضعیت پایدار عامل هنوز تعیین‌تکلیف نشده است؛ پاک‌سازی انجام نشد: " + ", ".join(blockers),
                            )
                        remove_temporary_files(directory, _PROGRESS_CLEANUP_FILES)
        except HTTPException:
            raise
        except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
            raise HTTPException(
                status_code=503,
                detail=f"پاک‌سازی امن فضای موقت ممکن نشد؛ checkpointها و وضعیت پایدار عامل حفظ شدند ({type(exc).__name__}).",
            ) from exc

    # On Windows the LocalService broker owns the shared repository lock and
    # cannot safely hand that lock back to this process. It cleans the protected
    # state files itself; worktree runtime files are preserved rather than
    # deleted after the broker releases its lock. POSIX cleanup runs under the
    # caller's repository lock and may remove these files safely.
    runtime_files_preserved: list[str] = []
    if broker_owns_cleanup:
        runtime_files_preserved = list(RUNTIME_CLEANUP_FILES)
    else:
        remove_temporary_files(runtime_directory(), RUNTIME_CLEANUP_FILES)

    # Absolute cleanup paths can disclose usernames and host directory layout.
    failed_files = sorted({Path(str(item).replace(chr(92), "/")).name for item in failed_files if str(item).strip()})

    preserved = [
        "current.json",
        "events.jsonl",
        "history.jsonl",
        "scorecard-baseline.json",
        "checkpoint files",
        "pending task/PR markers",
        *runtime_files_preserved,
    ]
    return {
        "cleaned": not failed_files,
        **({"recovery": recovery} if recovery is not None else {}),
        "files_removed": removed,
        "bytes_removed": removed_bytes,
        "failed_files": failed_files,
        "preserved": preserved,
        "message": (
            "پاک‌سازی داده‌های امن انجام شد؛ تاریخچه، checkpointها و وضعیت پایدار عامل حفظ شدند."
            + (" فایل‌های runtime داخل worktree برای جلوگیری از race حفظ شدند." if runtime_files_preserved else "")
            if not failed_files
            else "پاک‌سازی ناقص بود؛ بعضی فایل‌های موقت به‌دلیل خطای دسترسی حذف نشدند."
        ),
    }


def clean_when_idle(*, broker_owns_cleanup: bool, require_idle, clean_locked, repository_execution_lock) -> dict[str, Any]:
    try:
        require_idle()
        if broker_owns_cleanup:
            # The Broker owns local repository/state/checkpoint locks, but it
            # cannot independently authenticate the remote GitHub workflow
            # state. Check remote admission before asking it to reconcile local
            # progress; an active/queued workflow must never be marked stale
            # merely because its local controller process has exited.
            return clean_locked()
        # POSIX uses the same repository lock as the Runner, then the helper
        # acquires durable-state and checkpoint-store locks in that order.
        with repository_execution_lock("ui-cleanup", "1", record_owner=False):
            require_idle()
            return clean_locked()
    except StateBrokerConflict as exc:
        blockers = set(getattr(exc, "blockers", []) or [])
        if blockers.intersection({"active_progress_run", "repository_execution_active", "pending_checkpoint", "checkpoint_store_busy"}):
            raise HTTPException(
                status_code=409,
                detail="Broker وضعیت اجرای فعال یا checkpoint را زیر قفل تأیید کرد؛ پاک‌سازی انجام نشد.",
            ) from exc
        raise HTTPException(
            status_code=503,
            detail="Broker نتوانست وضعیت پاک‌سازی را به‌صورت امن تأیید کند.",
        ) from exc
    except RuntimeError as exc:
        if "Another autonomous execution owns this repository worktree" in str(exc) or "repository lock busy" in str(exc):
            raise HTTPException(
                status_code=409,
                detail="اجرای دیگری مالک worktree است؛ پاک‌سازی تا آزادشدن قفل انجام نمی‌شود.",
            ) from exc
        raise HTTPException(
            status_code=503,
            detail=f"قفل یا پاک‌سازی امن فضای عامل در دسترس نیست ({type(exc).__name__}).",
        ) from exc



def cleanup_shared_state(
    *,
    native_state_enabled,
    state_directory,
    verify_remote_run,
    ensure_remote_idle,
    cleanup_shared_progress_data,
) -> dict[str, Any]:
    """Run the authoritative state cleanup through its current state owner."""
    if native_state_enabled():
        from .autonomous_engineering_native_recovery import cleanup_native_progress

        return cleanup_native_progress(
            state_directory(),
            verify_remote=verify_remote_run,
            ensure_remote_idle=ensure_remote_idle,
        )
    return cleanup_shared_progress_data()


def ensure_no_active_workflow(*, workflow_runs, authenticated_gh, active_run_states) -> None:
    """Refuse cleanup while any remote engineering workflow remains active."""
    runs = workflow_runs(authenticated_gh())
    if any(item.get("status") in active_run_states for item in runs):
        raise HTTPException(
            status_code=409,
            detail="عامل هنوز اجرای فعال یا در صف دارد؛ پاک‌سازی داده‌های موقت تا پایان اجرا مجاز نیست.",
        )



def broker_owns_cleanup(*, native_state_enabled, is_windows) -> bool:
    """Select the protected Broker cleanup owner for the active host/runtime."""
    return bool(native_state_enabled() or is_windows())
