"""Bounded Codex process runner with parent-liveness and descendant ownership checks."""

from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import queue
import signal
import subprocess
import sys
import threading
import time
from typing import Any


try:
    from .autonomous_engineering_process_job import WindowsProcessJob
except ImportError:  # Direct execution from this module's scripts directory.
    from autonomous_engineering_process_job import WindowsProcessJob

try:
    from .autonomous_engineering_process_group import terminate_process_group
except ImportError:  # Direct execution from this module's scripts directory.
    from autonomous_engineering_process_group import terminate_process_group



def _load_psutil():
    """Load process inspection only when a process-identity operation is invoked."""
    try:
        return importlib.import_module("psutil")
    except ImportError as exc:
        raise RuntimeError(
            "psutil is required for Codex process identity verification; install project runtime dependencies."
        ) from exc


def capture_parent_chain(max_depth: int = 4) -> list[dict[str, float | int]]:
    psutil = _load_psutil()
    chain: list[dict[str, float | int]] = []
    process = psutil.Process(os.getpid())
    for index in range(max_depth):
        chain.append({"pid": process.pid, "started_at": float(process.create_time())})
        if index + 1 >= max_depth:
            break
        parent = process.parent()
        if parent is None:
            break
        process = parent
    return chain


def parent_chain_is_alive(chain: list[dict[str, Any]]) -> bool:
    if not isinstance(chain, list) or not chain:
        return False
    psutil = _load_psutil()
    seen_pids: set[int] = set()
    for item in chain:
        if not isinstance(item, dict):
            return False
        try:
            pid = item.get("pid")
            started_at = item.get("started_at")
            if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0 or pid in seen_pids:
                return False
            if (
                isinstance(started_at, bool)
                or not isinstance(started_at, (int, float))
                or not math.isfinite(float(started_at))
                or started_at <= 0
            ):
                return False
            process = psutil.Process(pid)
            if not process.is_running():
                return False
            actual_started_at = float(process.create_time())
            if not math.isfinite(actual_started_at) or abs(actual_started_at - float(started_at)) > 0.02:
                return False
            seen_pids.add(pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError, TypeError, ValueError):
            return False
    return True


def _diagnostic(message: str) -> None:
    try:
        print(message, file=sys.stderr)
    except (OSError, ValueError):
        pass


def _terminate_process(process: subprocess.Popen[bytes], job: WindowsProcessJob) -> None:
    if os.name == "nt":
        # Closing the kill-on-close job terminates Codex and every descendant.
        job.close()
    else:
        terminate_process_group(process.pid)
    if process.poll() is None:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def run(
    command: list[str],
    timeout_seconds: int,
    parent_chain: list[dict[str, Any]],
    *,
    attach_current_process: bool = False,
    parent_job_managed: bool = False,
    parent_group_managed: bool = False,
) -> int:
    if (
        not isinstance(command, list)
        or not command
        or any(not isinstance(argument, str) or not argument for argument in command)
        or isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, int)
        or timeout_seconds < 1
    ):
        raise ValueError("A command and a positive integer timeout are required.")
    if not isinstance(attach_current_process, bool):
        raise ValueError("attach_current_process must be a boolean.")
    if not isinstance(parent_job_managed, bool) or not isinstance(parent_group_managed, bool):
        raise ValueError("Parent ownership flags must be booleans.")
    if parent_job_managed and parent_group_managed:
        raise ValueError("Windows Job Object and POSIX process-group ownership are mutually exclusive.")
    if (parent_job_managed or parent_group_managed) and not attach_current_process:
        raise ValueError("External process ownership requires an explicit parent-chain contract.")
    if not parent_chain_is_alive(parent_chain):
        _diagnostic("Codex launch refused: the owning controller process chain is no longer verifiable.")
        return 125

    job = WindowsProcessJob()
    external_job_managed = os.name == "nt" and parent_job_managed
    external_group_managed = os.name != "nt" and parent_group_managed
    if not external_job_managed and not external_group_managed:
        job.__enter__()
    process: subprocess.Popen[bytes] | None = None
    process_tree_cleaned = False
    owner_bound_windows_job = os.name == "nt" and attach_current_process and not external_job_managed
    try:
        if owner_bound_windows_job:
            job.attach_current_process_to_owner(int(parent_chain[0]["pid"]))
        creationflags = (
            0 if owner_bound_windows_job or external_job_managed
            else WindowsProcessJob.CREATE_SUSPENDED if os.name == "nt"
            else 0
        )
        process = subprocess.Popen(
            command,
            stdin=None,
            stdout=subprocess.PIPE,
            stderr=None,
            bufsize=0,
            creationflags=creationflags,
            start_new_session=os.name != "nt" and not external_group_managed,
        )
        if os.name == "nt" and not owner_bound_windows_job and not external_job_managed:
            job.assign_and_resume(process)
        assert process.stdout is not None
        events: queue.Queue[bytes | None] = queue.Queue()

        def read_output() -> None:
            try:
                for chunk in iter(process.stdout.readline, b""):
                    events.put(chunk)
            finally:
                events.put(None)

        reader = threading.Thread(target=read_output, name="codex-output-reader", daemon=True)
        reader.start()
        deadline = time.monotonic() + timeout_seconds
        stream_closed = False
        while not stream_closed:
            if not parent_chain_is_alive(parent_chain):
                _diagnostic("Codex stopped because its owning controller exited or its PID identity changed.")
                if owner_bound_windows_job:
                    job.terminate(125)
                    os._exit(125)
                if external_job_managed:
                    return 125
                if external_group_managed:
                    try:
                        os.killpg(os.getpgrp(), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    os._exit(125)
                _terminate_process(process, job)
                process_tree_cleaned = True
                return 125
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                _diagnostic(f"Codex exceeded its {timeout_seconds}-second execution budget and was terminated.")
                if owner_bound_windows_job:
                    job.terminate(124)
                    os._exit(124)
                if external_job_managed or external_group_managed:
                    return 124
                _terminate_process(process, job)
                process_tree_cleaned = True
                return 124
            try:
                chunk = events.get(timeout=min(0.05, remaining))
            except queue.Empty:
                if process.poll() is not None and reader.is_alive() is False:
                    break
                continue
            if chunk is None:
                stream_closed = True
            else:
                try:
                    sys.stdout.buffer.write(chunk)
                    sys.stdout.buffer.flush()
                except (OSError, ValueError):
                    _diagnostic("Codex supervisor output owner disappeared; terminating the owned process tree.")
                    if owner_bound_windows_job:
                        job.terminate(125)
                        os._exit(125)
                    if external_job_managed:
                        return 125
                    if external_group_managed:
                        try:
                            os.killpg(os.getpgrp(), signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        os._exit(125)
                    _terminate_process(process, job)
                    process_tree_cleaned = True
                    return 125
        while process.poll() is None:
            if not parent_chain_is_alive(parent_chain):
                print("Codex stopped because its owning controller exited or its PID identity changed.", file=sys.stderr)
                if owner_bound_windows_job:
                    job.terminate(125)
                    os._exit(125)
                if external_job_managed:
                    return 125
                if external_group_managed:
                    try:
                        os.killpg(os.getpgrp(), signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    os._exit(125)
                _terminate_process(process, job)
                process_tree_cleaned = True
                return 125
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                print(f"Codex exceeded its {timeout_seconds}-second execution budget and was terminated.", file=sys.stderr)
                if owner_bound_windows_job:
                    job.terminate(124)
                    os._exit(124)
                if external_job_managed or external_group_managed:
                    return 124
                _terminate_process(process, job)
                process_tree_cleaned = True
                return 124
            time.sleep(min(0.05, remaining))
        exit_code = int(process.wait())
        if owner_bound_windows_job:
            job.terminate(exit_code)
            os._exit(exit_code)
        if external_job_managed or external_group_managed:
            return exit_code
        if os.name != "nt":
            _terminate_process(process, job)
            process_tree_cleaned = True
        return exit_code
    finally:
        if process is not None and not process_tree_cleaned and not external_job_managed and not external_group_managed:
            if owner_bound_windows_job and process.poll() is None:
                job.terminate(125)
                os._exit(125)
            if os.name != "nt":
                _terminate_process(process, job)
            elif not owner_bound_windows_job and process.poll() is None:
                _terminate_process(process, job)
        job.close()

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout-seconds", type=int, required=True)
    parser.add_argument("--parent-chain", required=True)
    ownership = parser.add_mutually_exclusive_group()
    ownership.add_argument("--parent-job-managed", action="store_true")
    ownership.add_argument("--parent-group-managed", action="store_true")
    known, command = parser.parse_known_args()
    if command and command[0] == "--":
        command = command[1:]
    try:
        chain = json.loads(known.parent_chain)
    except (TypeError, ValueError):
        raise SystemExit("Invalid Codex parent-process ownership metadata.")
    if not isinstance(chain, list):
        raise SystemExit("Invalid Codex parent-process ownership metadata.")
    return run(
        command, known.timeout_seconds, chain,
        attach_current_process=True,
        parent_job_managed=known.parent_job_managed,
        parent_group_managed=known.parent_group_managed,
    )


if __name__ == "__main__":
    raise SystemExit(main())
