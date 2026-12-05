from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd()).resolve()
_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

try:
    from .autonomous_engineering_command_runner import run_command
except ImportError:  # Direct execution from this module's scripts directory.
    from autonomous_engineering_command_runner import run_command

try:
    from .autonomous_engineering_checkpoint_contract import (
        SCHEMA_VERSION,
        build_checkpoint_metadata,
    )
    from .autonomous_engineering_checkpoint_process import (
        process_start_time,
        stop_owned_watcher,
    )
    from ..infrastructure.checkpoint_lock import checkpoint_store_lock
    from ..infrastructure.state import execution_state_directory
except ImportError:  # Direct execution from this module's scripts directory.
    from autonomous_engineering_checkpoint_contract import (
        SCHEMA_VERSION,
        build_checkpoint_metadata,
    )
    from autonomous_engineering_checkpoint_process import (
        process_start_time,
        stop_owned_watcher,
    )
    from infrastructure.checkpoint_lock import checkpoint_store_lock
    from infrastructure.state import execution_state_directory

POLL_SECONDS = 20
CHECKPOINT_INDEX_NAME = "latest-worktree-checkpoint.json"


def store_dir() -> Path:
    return execution_state_directory()


def _identity(run_id: str, task: int) -> str:
    safe_run = str(run_id)
    if (
        not safe_run or len(safe_run) > 100
        or any(not (ch.isalnum() or ch in "-_") for ch in safe_run)
        or task < 1
    ):
        raise ValueError("Invalid checkpoint run/task identity")
    return f"{safe_run}-{task}"


def paths(run_id: str, task: int) -> dict[str, Path]:
    directory = store_dir()
    identity = _identity(run_id, task)
    stem = f"worktree-checkpoint-{identity}"
    return {
        "directory": directory,
        "patch": directory / f"{stem}.patch",
        "metadata": directory / f"{stem}.json",
        "plan": directory / f"worktree-plan-{identity}.json",
        "stop": directory / f"{stem}.stop",
    }


def watcher_marker_paths(
    run_id: str, task: int, *, state: dict[str, Path] | None = None,
) -> tuple[Path, Path]:
    state = state if state is not None else paths(run_id, task)
    stem = state["metadata"].stem
    return (state["directory"] / f"{stem}.ready", state["directory"] / f"{stem}.error")


GIT_COMMAND_TIMEOUT_SECONDS = 120


def git(
    *args: str,
    check: bool = True,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    result = run_command(
        ["git", *args],
        cwd=ROOT,
        env=env,
        capture=True,
        timeout_seconds=GIT_COMMAND_TIMEOUT_SECONDS,
    )
    if check and result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "Git checkpoint command failed")[-3000:])
    return result


def _atomic_write(path: Path, data: str | bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    if isinstance(data, bytes):
        temporary.write_bytes(data)
    else:
        temporary.write_text(data, encoding="utf-8", newline="")
    temporary.replace(path)


def stop_existing_watcher(metadata: dict[str, Any] | None) -> None:
    stop_owned_watcher(metadata, script_path=Path(__file__).resolve())


def _checkpoint_index_payload(metadata: dict[str, Any], state: dict[str, Path]) -> dict[str, Any] | None:
    """Build the fixed, path-free status record consumed by the local State Broker."""
    run_id = metadata.get("run_id")
    task = metadata.get("task")
    base_sha = metadata.get("base_sha")
    updated_at = metadata.get("updated_at")
    if (
        not isinstance(run_id, str) or not run_id
        or len(run_id) > 100
        or any(not (ch.isascii() and (ch.isalnum() or ch in "-_")) for ch in run_id)
        or isinstance(task, bool) or not isinstance(task, int) or task < 1
        or not isinstance(base_sha, str) or len(base_sha) != 40
        or any(ch not in "0123456789abcdef" for ch in base_sha)
        or isinstance(updated_at, bool) or not isinstance(updated_at, (int, float))
        or not math.isfinite(float(updated_at))
    ):
        return None
    patch_path = state["patch"]
    if not patch_path.is_file():
        raise RuntimeError("Checkpoint patch is unavailable while publishing its status index.")
    patch_bytes = patch_path.stat().st_size
    declared_bytes = metadata.get("patch_bytes")
    if declared_bytes is not None and (
        isinstance(declared_bytes, bool)
        or not isinstance(declared_bytes, int)
        or declared_bytes != patch_bytes
    ):
        raise RuntimeError("Checkpoint patch size changed while publishing its status index.")
    return {
        "schema_version": 1,
        "active": True,
        "run_id": run_id,
        "task": task,
        "base_sha": base_sha,
        "updated_at": float(updated_at),
        "patch_bytes": patch_bytes,
        "plan_available": state["plan"].is_file(),
    }


def _write_checkpoint_index_unlocked(metadata: dict[str, Any], state: dict[str, Path]) -> None:
    payload = _checkpoint_index_payload(metadata, state)
    if payload is None:
        raise RuntimeError("Checkpoint metadata cannot be represented by the shared broker index; preserving checkpoint files.")
    _atomic_write(
        state["directory"] / CHECKPOINT_INDEX_NAME,
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n",
    )


def _deactivate_checkpoint_index_unlocked(
    directory: Path, run_id: str, task: int,
) -> None:
    """Deactivate only the exact checkpoint being cleared; preserve other owners."""
    index_path = directory / CHECKPOINT_INDEX_NAME
    if not index_path.is_file():
        # The old shared-name layout takes precedence during recovery. Leave
        # its migration to the existing restore path, outside this lock.
        shared = (directory / "worktree-checkpoint.json", directory / "worktree-checkpoint.patch")
        if any(path.exists() for path in shared):
            raise RuntimeError("Legacy shared checkpoint must be reconciled before clearing a scoped checkpoint.")
        latest = _latest_unindexed_checkpoint(directory)
        if latest is None or (latest[0]["run_id"], latest[0]["task"]) != (run_id, task):
            return
    else:
        indexed = _read_checkpoint_index(directory)
        if not indexed or (indexed[0]["run_id"], indexed[0]["task"]) != (run_id, task):
            return
    _atomic_write(
        index_path,
        json.dumps({
            "schema_version": 1,
            "active": False,
            "updated_at": time.time(),
        }, sort_keys=True) + "\n",
    )


def _read_checkpoint_index(
    directory: Path,
) -> tuple[dict[str, Any], dict[str, Path]] | None | bool:
    """Read the authoritative pointer; False is an explicit empty state."""
    index_path = directory / CHECKPOINT_INDEX_NAME
    if not index_path.is_file():
        return None
    try:
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("Checkpoint index is unreadable; refusing stale-checkpoint fallback.") from exc
    if (
        not isinstance(index, dict)
        or index.get("schema_version") != 1
        or not isinstance(index.get("active"), bool)
    ):
        raise RuntimeError("Checkpoint index is malformed; refusing stale-checkpoint fallback.")
    if index["active"] is False:
        return False
    run_id = index.get("run_id")
    task = index.get("task")
    if (
        not isinstance(run_id, str) or not run_id
        or len(run_id) > 100
        or any(not (ch.isascii() and (ch.isalnum() or ch in "-_")) for ch in run_id)
        or isinstance(task, bool) or not isinstance(task, int) or task < 1
    ):
        raise RuntimeError("Checkpoint index identity is invalid; preserving all checkpoint state.")
    state = paths(run_id, task)
    metadata = read_metadata(run_id, task, state=state)
    if metadata is None:
        raise RuntimeError("Checkpoint index points to missing metadata; preserving all checkpoint state.")
    expected = _checkpoint_index_payload(metadata, state)
    if expected is None:
        raise RuntimeError("Checkpoint index points to an unsupported checkpoint; preserving all checkpoint state.")
    for key in ("schema_version", "active", "run_id", "task", "base_sha", "patch_bytes", "updated_at"):
        if index.get(key) != expected.get(key):
            raise RuntimeError(f"Checkpoint index does not match {key}; preserving all checkpoint state.")
    return metadata, state


def read_metadata(
    run_id: str, task: int, *, state: dict[str, Path] | None = None,
) -> dict[str, Any] | None:
    metadata_path = (state if state is not None else paths(run_id, task))["metadata"]
    try:
        raw = metadata_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise RuntimeError(
            "Checkpoint metadata cannot be read; refusing to replace or recover unknown owner state."
        ) from exc
    try:
        value = json.loads(raw)
    except ValueError as exc:
        raise RuntimeError(
            "Checkpoint metadata is malformed; refusing to replace or recover unknown owner state."
        ) from exc
    if not isinstance(value, dict):
        raise RuntimeError(
            "Checkpoint metadata has an invalid shape; refusing to replace or recover unknown owner state."
        )
    if (value.get("run_id"), value.get("task")) != (run_id, task):
        raise RuntimeError("Checkpoint metadata belongs to a different run or task; preserving its files.")
    schema = value.get("schema_version")
    run_id = value.get("run_id")
    task = value.get("task")
    base_sha = value.get("base_sha")
    updated_at = value.get("updated_at")
    patch_bytes = value.get("patch_bytes")
    watcher_pid = value.get("watcher_pid")
    watcher_started_at = value.get("watcher_started_at")
    watcher_ready = value.get("watcher_ready")
    if (
        isinstance(schema, bool) or schema not in {2, 3, 4}
        or not isinstance(run_id, str) or not run_id
        or isinstance(task, bool) or not isinstance(task, int) or task < 1
        or not isinstance(base_sha, str) or len(base_sha) != 40
        or any(ch not in "0123456789abcdef" for ch in base_sha)
        or isinstance(updated_at, bool) or not isinstance(updated_at, (int, float))
        or not math.isfinite(float(updated_at))
        or isinstance(patch_bytes, bool) or not isinstance(patch_bytes, int) or patch_bytes < 0
        or (
            watcher_pid is not None
            and (
                isinstance(watcher_pid, bool)
                or not isinstance(watcher_pid, int)
                or watcher_pid <= 0
            )
        )
        or (watcher_ready is not None and not isinstance(watcher_ready, bool))
        or (
            watcher_started_at is not None
            and (
                isinstance(watcher_started_at, bool)
                or not isinstance(watcher_started_at, (int, float))
                or not math.isfinite(float(watcher_started_at))
                or watcher_started_at <= 0
            )
        )
        or (
            schema == 4 and watcher_ready is True
            and (watcher_pid is None or watcher_started_at is None)
        )
    ):
        raise RuntimeError(
            "Checkpoint metadata violates its supported v2-v4 ownership contract; "
            "refusing to replace or recover unknown owner state."
        )
    _identity(run_id, task)
    return value


def _write_snapshot_unlocked(
    base_sha: str,
    run_id: str,
    task: int,
    watcher_pid: int | None = None,
    watcher_started_at: float | None = None,
    *,
    state: dict[str, Path] | None = None,
) -> None:
    state = state if state is not None else paths(run_id, task)
    state["directory"].mkdir(parents=True, exist_ok=True)
    # The watcher runs concurrently with Codex. Keep both its index and any
    # intent-to-add objects outside the repository: CI and some managed
    # workspaces mount the checkout read-only. Existing objects are read only
    # through Git's alternate-object mechanism.
    object_result = git("rev-parse", "--git-path", "objects")
    object_path = Path((object_result.stdout or "").strip())
    if not object_path.is_absolute():
        object_path = ROOT / object_path
    source_objects = object_path.resolve()
    if not source_objects.is_dir():
        raise RuntimeError("The repository Git object directory is unavailable.")

    with tempfile.TemporaryDirectory(
        prefix="checkpoint-git-", dir=state["directory"],
    ) as temporary_directory:
        temporary_root = Path(temporary_directory)
        object_directory = temporary_root / "objects"
        object_directory.mkdir()
        descriptor, index_name = tempfile.mkstemp(
            prefix="checkpoint-index-", suffix=".tmp", dir=temporary_root,
        )
        os.close(descriptor)
        index_path = Path(index_name)
        index_env = os.environ.copy()
        index_env["GIT_INDEX_FILE"] = str(index_path)
        index_env["GIT_OBJECT_DIRECTORY"] = str(object_directory)
        index_env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = str(source_objects)
        try:
            git("read-tree", base_sha, env=index_env)
            git("add", "-N", "-A", "--", "app", "tests", "docs", "scripts", env=index_env)
            result = git(
                "diff", "--binary", base_sha, "--",
                "app", "tests", "docs", "scripts",
                ":!scripts/autonomous_engineering_cycle.py",
                ":!scripts/autonomous_engineering_checkpoint.py",
                ":!scripts/autonomous_engineering_progress.py",
                ":!scripts/autonomous_engineering_state.py",
                env=index_env,
            )
        finally:
            index_path.unlink(missing_ok=True)
            index_path.with_name(index_path.name + ".lock").unlink(missing_ok=True)
    previous = read_metadata(run_id, task, state=state)
    preserve_existing_patch = (
        not result.stdout
        and state["patch"].is_file()
        and state["patch"].stat().st_size > 0
        and previous
        and previous.get("base_sha") == base_sha
        and previous.get("run_id") == run_id
        and previous.get("task") == task
    )
    if not preserve_existing_patch:
        _atomic_write(state["patch"], result.stdout)
    plan = ROOT / ".agent-progress.json"
    if plan.is_file():
        _atomic_write(state["plan"], plan.read_bytes())
    metadata = build_checkpoint_metadata(
        base_sha=base_sha,
        run_id=run_id,
        task=task,
        watcher_pid=watcher_pid,
        watcher_started_at=watcher_started_at,
        updated_at=time.time(),
        patch_bytes=state["patch"].stat().st_size if state["patch"].exists() else 0,
    )
    # This atomic metadata replacement is the readiness commit point. The
    # controller must not depend on a second, separately published marker.
    _atomic_write(state["metadata"], json.dumps(metadata, ensure_ascii=False, sort_keys=True) + "\n")
    _write_checkpoint_index_unlocked(metadata, state)


def write_snapshot(
    base_sha: str,
    run_id: str,
    task: int,
    watcher_pid: int | None = None,
    watcher_started_at: float | None = None,
) -> None:
    state = paths(run_id, task)
    with checkpoint_store_lock(state["directory"]):
        _write_snapshot_unlocked(
            base_sha, run_id, task, watcher_pid, watcher_started_at, state=state,
        )


def watch(base_sha: str, run_id: str, task: int, interval: int) -> int:
    state = paths(run_id, task)
    ready_path, error_path = watcher_marker_paths(run_id, task, state=state)
    state["directory"].mkdir(parents=True, exist_ok=True)
    # The watcher owns the checkpoint store for its full lifetime. A second
    # watcher fails immediately instead of stopping or overwriting this owner.
    with checkpoint_store_lock(state["directory"], timeout_seconds=0):
        # Reconcile legacy watchers that predate the lifetime lock. A current
        # watcher cannot reach this point while holding the same OS lock.
        stop_existing_watcher(read_metadata(run_id, task, state=state))
        state["stop"].unlink(missing_ok=True)
        ready_path.unlink(missing_ok=True)
        error_path.unlink(missing_ok=True)
        watcher_started_at = process_start_time(os.getpid())
        try:
            _write_snapshot_unlocked(base_sha, run_id, task, os.getpid(), watcher_started_at, state=state)
            # Atomic metadata replacement is the readiness commit point.
        except Exception as exc:
            try:
                _atomic_write(error_path, f"{type(exc).__name__}: {exc}\n")
            except OSError as marker_exc:
                print(
                    f"Watcher startup failed ({type(exc).__name__}: {exc}); "
                    f"error marker also failed ({type(marker_exc).__name__}: {marker_exc})",
                    file=sys.stderr,
                )
            raise
        while not state["stop"].exists():
            try:
                _write_snapshot_unlocked(base_sha, run_id, task, os.getpid(), watcher_started_at, state=state)
            except (OSError, RuntimeError) as exc:
                print(f"Checkpoint snapshot skipped: {type(exc).__name__}: {exc}", file=sys.stderr)
            time.sleep(max(5, min(interval, 120)))
    return 0


def _latest_checkpoint() -> tuple[dict[str, Any], dict[str, Path]] | None:
    directory = store_dir()
    indexed = _read_checkpoint_index(directory)
    if indexed is not None:
        return indexed if indexed is not False else None
    # Migrate legacy shared state under the same OS lock used by current watchers.
    legacy_metadata_path = directory / "worktree-checkpoint.json"
    legacy_patch_path = directory / "worktree-checkpoint.patch"
    legacy_plan_path = directory / "worktree-plan.json"
    if legacy_metadata_path.is_file() and legacy_patch_path.is_file():
        try:
            with checkpoint_store_lock(directory):
                if legacy_metadata_path.is_file() and legacy_patch_path.is_file():
                    legacy = json.loads(legacy_metadata_path.read_text(encoding="utf-8"))
                    if not isinstance(legacy, dict):
                        raise ValueError("Legacy checkpoint metadata must be an object.")
                    legacy_run = legacy.get("run_id")
                    legacy_task = legacy.get("task")
                    legacy_base = legacy.get("base_sha")
                    if (
                        not isinstance(legacy_run, str) or not legacy_run
                        or isinstance(legacy_task, bool) or not isinstance(legacy_task, int) or legacy_task < 1
                        or not isinstance(legacy_base, str) or len(legacy_base) != 40
                        or any(ch not in "0123456789abcdef" for ch in legacy_base)
                    ):
                        raise ValueError("Legacy checkpoint ownership metadata is invalid.")
                    destination = paths(legacy_run, legacy_task)
                    stop_existing_watcher(legacy)
                    if not destination["patch"].exists():
                        _atomic_write(destination["patch"], legacy_patch_path.read_bytes())
                    if legacy_plan_path.is_file() and not destination["plan"].exists():
                        _atomic_write(destination["plan"], legacy_plan_path.read_bytes())
                    migrated = {
                        **legacy,
                        "schema_version": SCHEMA_VERSION,
                        "run_id": legacy_run,
                        "task": legacy_task,
                        "watcher_pid": None,
                        "watcher_started_at": None,
                        "watcher_ready": False,
                        "updated_at": float(legacy.get("updated_at", time.time())),
                        "patch_bytes": destination["patch"].stat().st_size,
                        "migrated_from_shared_state": True,
                    }
                    _atomic_write(
                        destination["metadata"],
                        json.dumps(migrated, ensure_ascii=False, sort_keys=True) + "\n",
                    )
                    _write_checkpoint_index_unlocked(migrated, destination)
                    legacy_metadata_path.unlink(missing_ok=True)
                    legacy_patch_path.unlink(missing_ok=True)
                    legacy_plan_path.unlink(missing_ok=True)
                    (directory / "worktree-checkpoint.stop").unlink(missing_ok=True)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            raise RuntimeError(
                "The legacy shared checkpoint could not be migrated safely; original files were preserved."
            ) from exc
    indexed = _read_checkpoint_index(directory)
    if indexed is False:
        return None
    if indexed is not None:
        return indexed
    return _latest_unindexed_checkpoint(directory)


def _latest_unindexed_checkpoint(directory: Path) -> tuple[dict[str, Any], dict[str, Path]] | None:
    candidates = []
    for metadata_path in directory.glob("worktree-checkpoint-*.json"):
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise RuntimeError(
                f"Checkpoint metadata {metadata_path.name} is unreadable; refusing stale-checkpoint fallback."
            ) from exc
        if not isinstance(metadata, dict):
            raise RuntimeError(
                f"Checkpoint metadata {metadata_path.name} has an invalid shape; preserving all checkpoint state."
            )
        schema = metadata.get("schema_version")
        run_id = metadata.get("run_id")
        task = metadata.get("task")
        base_sha = metadata.get("base_sha")
        updated_at = metadata.get("updated_at")
        patch_bytes = metadata.get("patch_bytes")
        if (
            isinstance(schema, bool) or schema not in {2, 3, 4}
            or not isinstance(run_id, str) or not run_id
            or isinstance(task, bool) or not isinstance(task, int) or task < 1
            or not isinstance(base_sha, str) or len(base_sha) != 40
            or any(ch not in "0123456789abcdef" for ch in base_sha)
            or isinstance(updated_at, bool) or not isinstance(updated_at, (int, float))
            or not math.isfinite(float(updated_at))
            or (
                patch_bytes is not None
                and (
                    isinstance(patch_bytes, bool)
                    or not isinstance(patch_bytes, int)
                    or patch_bytes < 0
                )
            )
            or (schema in {3, 4} and patch_bytes is None)
        ):
            raise RuntimeError(
                f"Checkpoint metadata {metadata_path.name} violates its supported v2-v4 contract; "
                "preserving all checkpoint state."
            )
        state = paths(run_id, task)
        if state["metadata"] != metadata_path or not state["patch"].is_file():
            raise RuntimeError(
                f"Checkpoint {metadata_path.name} is incomplete; refusing to restore an older checkpoint."
            )
        actual_patch_bytes = state["patch"].stat().st_size
        if patch_bytes is not None and patch_bytes != actual_patch_bytes:
            raise RuntimeError(
                f"Checkpoint {metadata_path.name} patch size does not match its metadata; preserving it."
            )
        candidates.append((float(updated_at), metadata, state))
    if not candidates:
        return None
    # Legacy stores have no index. Do not acquire the watcher's lifetime lock
    # here: restore() first stops the prior watcher, then publishes the index
    # while holding that lock. Until then the broker uses current.json fallback.
    newest, metadata, state = max(candidates, key=lambda item: item[0])
    if sum(stamp == newest for stamp, _, _ in candidates) > 1:
        raise RuntimeError("Legacy checkpoints have ambiguous timestamps; preserving all candidates.")
    return metadata, state


def restore(base_sha: str) -> bool:
    latest = _latest_checkpoint()
    if latest is None:
        return False
    metadata, state = latest
    stop_existing_watcher(metadata)
    with checkpoint_store_lock(state["directory"]):
        selected = _read_checkpoint_index(state["directory"])
        if selected is False or (selected and selected[1]["metadata"] != state["metadata"]):
            raise RuntimeError("Checkpoint ownership changed during recovery; preserving all checkpoint data.")
        current_metadata = read_metadata(str(metadata["run_id"]), int(metadata["task"]), state=state)
        if current_metadata is None or current_metadata.get("base_sha") != metadata.get("base_sha"):
            raise RuntimeError("Checkpoint ownership changed during recovery; preserving all checkpoint data.")
        metadata = current_metadata
        _atomic_write(state["stop"], "stop\n")
        _write_checkpoint_index_unlocked(current_metadata, state)
        current_head = git("rev-parse", "HEAD").stdout.strip()
        if current_head != base_sha:
            raise RuntimeError("The checked-out HEAD does not match the immutable base SHA; checkpoint was preserved.")
        saved_base = metadata.get("base_sha")
        if saved_base != base_sha:
            print(
                "Checkpoint base differs from current main; attempting a strict context-checked restore. "
                "The checkpoint remains untouched if any hunk cannot be applied cleanly.",
                file=sys.stderr,
            )
        # Git patches are byte-oriented. Passing text input makes subprocess
        # translate newlines on Windows, corrupting patch context before Git sees it.
        patch = state["patch"].read_bytes()
        if metadata.get("patch_bytes") != len(patch):
            raise RuntimeError("Checkpoint patch size does not match its ownership metadata; preserving it.")
        if not patch.strip():
            if state["plan"].is_file():
                (ROOT / ".agent-progress.json").write_bytes(state["plan"].read_bytes())
                return True
            return False
        check = run_command(
            ["git", "apply", "--check", "--binary"],
            input_data=patch,
            cwd=ROOT,
            env=None,
            capture=True,
            timeout_seconds=GIT_COMMAND_TIMEOUT_SECONDS,
        )
        if check.returncode:
            raise RuntimeError("The saved worktree checkpoint no longer applies cleanly; it was preserved.")
        apply = run_command(
            ["git", "apply", "--binary"],
            input_data=patch,
            cwd=ROOT,
            env=None,
            capture=True,
            timeout_seconds=GIT_COMMAND_TIMEOUT_SECONDS,
        )
        if apply.returncode:
            raise RuntimeError("Could not restore the saved worktree checkpoint; it was preserved.")
        if state["plan"].is_file():
            (ROOT / ".agent-progress.json").write_bytes(state["plan"].read_bytes())
        return True


def snapshot(base_sha: str, run_id: str, task: int) -> None:
    write_snapshot(base_sha, run_id, task, None)


def stop(run_id: str, task: int) -> None:
    state = paths(run_id, task)
    metadata = read_metadata(run_id, task, state=state)
    stop_existing_watcher(metadata)
    with checkpoint_store_lock(state["directory"]):
        _atomic_write(state["stop"], "stop\n")


def clear(run_id: str, task: int) -> None:
    state = paths(run_id, task)
    metadata = read_metadata(run_id, task, state=state)
    stop_existing_watcher(metadata)
    with checkpoint_store_lock(state["directory"]):
        _deactivate_checkpoint_index_unlocked(state["directory"], run_id, task)
        _atomic_write(state["stop"], "stop\n")
        for key in ("patch", "metadata", "plan", "stop"):
            state[key].unlink(missing_ok=True)
        ready, error = watcher_marker_paths(run_id, task)
        ready.unlink(missing_ok=True)
        error.unlink(missing_ok=True)


def clear_latest() -> None:
    latest = _latest_checkpoint()
    if latest is None:
        return
    metadata, state = latest
    stop_existing_watcher(metadata)
    with checkpoint_store_lock(state["directory"]):
        current_metadata = read_metadata(str(metadata["run_id"]), int(metadata["task"]), state=state)
        if current_metadata is None:
            raise RuntimeError("Checkpoint disappeared during cleanup; preserving unknown ownership state.")
        _deactivate_checkpoint_index_unlocked(state["directory"], str(metadata["run_id"]), int(metadata["task"]))
        _atomic_write(state["stop"], "stop\n")
        for key in ("patch", "metadata", "plan", "stop"):
            state[key].unlink(missing_ok=True)
        ready, error = watcher_marker_paths(str(metadata["run_id"]), int(metadata["task"]), state=state)
        ready.unlink(missing_ok=True)
        error.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command", required=True)
    watcher = subs.add_parser("watch")
    watcher.add_argument("--base-sha", required=True)
    watcher.add_argument("--run-id", required=True)
    watcher.add_argument("--task", required=True, type=int)
    watcher.add_argument("--interval", type=int, default=POLL_SECONDS)
    restore_parser = subs.add_parser("restore")
    restore_parser.add_argument("--base-sha", required=True)
    snapshot_parser = subs.add_parser("snapshot")
    snapshot_parser.add_argument("--base-sha", required=True)
    snapshot_parser.add_argument("--run-id", required=True)
    snapshot_parser.add_argument("--task", required=True, type=int)
    stop_parser = subs.add_parser("stop")
    stop_parser.add_argument("--run-id", required=True)
    stop_parser.add_argument("--task", required=True, type=int)
    clear_parser = subs.add_parser("clear")
    clear_parser.add_argument("--run-id", required=True)
    clear_parser.add_argument("--task", required=True, type=int)
    subs.add_parser("clear-latest")
    args = parser.parse_args()
    if args.command == "watch":
        return watch(args.base_sha, args.run_id, args.task, args.interval)
    if args.command == "restore":
        print("restored" if restore(args.base_sha) else "no-checkpoint")
        return 0
    if args.command == "snapshot":
        snapshot(args.base_sha, args.run_id, args.task)
        return 0
    if args.command == "stop":
        stop(args.run_id, args.task)
        return 0
    if args.command == "clear-latest":
        clear_latest()
        return 0
    clear(args.run_id, args.task)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Autonomous checkpoint failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(1)
