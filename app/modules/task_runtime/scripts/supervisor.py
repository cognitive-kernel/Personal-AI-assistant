"""Supervise the external Task Runtime worker process with health checks and bounded restarts."""
from __future__ import annotations

import importlib.util
import ipaddress
import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Sequence
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .external_worker import _port

logger = logging.getLogger("task_runtime.supervisor")


def _float_setting(name: str, default: float, *, minimum: float, maximum: float) -> float:
    raw = os.environ.get(name, str(default)).strip()
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number.") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum:g} and {maximum:g}.")
    return value


def _int_setting(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.environ.get(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer.") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


@dataclass(frozen=True)
class SupervisorConfig:
    host: str = "127.0.0.1"
    port: int = 8081
    probe_interval: float = 1.0
    startup_timeout: float = 30.0
    shutdown_timeout: float = 15.0
    restart_initial_delay: float = 1.0
    restart_max_delay: float = 30.0
    max_restarts: int = 10
    failure_threshold: int = 3

    def __post_init__(self) -> None:
        try:
            address = ipaddress.ip_address(self.host)
        except ValueError as exc:
            raise ValueError("Supervisor host must be a loopback IP literal.") from exc
        if not address.is_loopback:
            raise ValueError("Supervisor host must be a loopback IP literal.")
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 1 <= self.port <= 65535:
            raise ValueError("Supervisor port must be an integer from 1 to 65535.")
        bounded = (
            ("probe_interval", self.probe_interval, 0.1, 60.0),
            ("startup_timeout", self.startup_timeout, 0.1, 300.0),
            ("shutdown_timeout", self.shutdown_timeout, 0.1, 120.0),
            ("restart_initial_delay", self.restart_initial_delay, 0.1, 60.0),
            ("restart_max_delay", self.restart_max_delay, 0.1, 300.0),
        )
        for name, value, minimum, maximum in bounded:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not minimum <= value <= maximum:
                raise ValueError(f"{name} must be between {minimum:g} and {maximum:g}.")
        if self.restart_max_delay < self.restart_initial_delay:
            raise ValueError("restart_max_delay must be greater than or equal to restart_initial_delay.")
        if isinstance(self.max_restarts, bool) or not isinstance(self.max_restarts, int) or not 0 <= self.max_restarts <= 1000:
            raise ValueError("max_restarts must be an integer from 0 to 1000.")
        if isinstance(self.failure_threshold, bool) or not isinstance(self.failure_threshold, int) or not 1 <= self.failure_threshold <= 20:
            raise ValueError("failure_threshold must be an integer from 1 to 20.")

    @classmethod
    def from_environment(cls) -> "SupervisorConfig":
        raw_host = os.environ.get("TASK_RUNTIME_SERVICE_HOST", "127.0.0.1").strip()
        try:
            address = ipaddress.ip_address(raw_host)
        except ValueError as exc:
            raise ValueError("TASK_RUNTIME_SERVICE_HOST must be a loopback IP literal; hostnames are not allowed by the supervisor.") from exc
        if not address.is_loopback:
            raise ValueError("TASK_RUNTIME_SERVICE_HOST must be a loopback IP literal.")
        host = str(address)
        port = _port(os.environ.get("TASK_RUNTIME_SERVICE_PORT", "8081"))
        config = cls(
            host=host,
            port=port,
            probe_interval=_float_setting(
                "TASK_RUNTIME_SUPERVISOR_PROBE_INTERVAL", 1.0, minimum=0.1, maximum=60.0
            ),
            startup_timeout=_float_setting(
                "TASK_RUNTIME_SUPERVISOR_STARTUP_TIMEOUT", 30.0, minimum=1.0, maximum=300.0
            ),
            shutdown_timeout=_float_setting(
                "TASK_RUNTIME_SUPERVISOR_SHUTDOWN_TIMEOUT", 15.0, minimum=1.0, maximum=120.0
            ),
            restart_initial_delay=_float_setting(
                "TASK_RUNTIME_SUPERVISOR_RESTART_INITIAL_DELAY", 1.0, minimum=0.1, maximum=60.0
            ),
            restart_max_delay=_float_setting(
                "TASK_RUNTIME_SUPERVISOR_RESTART_MAX_DELAY", 30.0, minimum=0.1, maximum=300.0
            ),
            max_restarts=_int_setting(
                "TASK_RUNTIME_SUPERVISOR_MAX_RESTARTS", 10, minimum=0, maximum=1000
            ),
            failure_threshold=_int_setting(
                "TASK_RUNTIME_SUPERVISOR_FAILURE_THRESHOLD", 3, minimum=1, maximum=20
            ),
        )
        if config.restart_max_delay < config.restart_initial_delay:
            raise ValueError(
                "TASK_RUNTIME_SUPERVISOR_RESTART_MAX_DELAY must be greater than or equal to "
                "TASK_RUNTIME_SUPERVISOR_RESTART_INITIAL_DELAY."
            )
        return config

    @property
    def health_url(self) -> str:
        authority = f"[{self.host}]" if ":" in self.host else self.host
        return f"http://{authority}:{self.port}/api/tasks/health"


class _RejectHealthRedirects(HTTPRedirectHandler):
    """Do not allow a loopback health probe to forward credentials to a redirect target."""

    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _open_health_request(request: Request, timeout: float):
    """Open only a direct loopback connection; never use proxies or follow redirects."""
    opener = build_opener(ProxyHandler({}), _RejectHealthRedirects())
    return opener.open(request, timeout=timeout)


def probe_health(config: SupervisorConfig, *, timeout: float | None = None) -> bool:
    """Return true only when the child API and its worker lanes are healthy."""
    headers = {"Accept": "application/json"}
    token = os.environ.get("TASK_RUNTIME_API_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(config.health_url, headers=headers, method="GET")
    probe_timeout = timeout if timeout is not None else min(2.0, max(0.1, config.probe_interval))
    try:
        with _open_health_request(request, timeout=probe_timeout) as response:
            if response.status != 200:
                return False
            raw = response.read(65537)
        if len(raw) > 65536:
            return False
        payload = json.loads(raw.decode("utf-8"))
    except (URLError, TimeoutError, OSError, ValueError, UnicodeError):
        return False
    return (
        isinstance(payload, dict)
        and payload.get("status") == "ok"
        and payload.get("contract_version") == 1
        and payload.get("workers_healthy") is True
    )


def _spawn_worker(command: Sequence[str]) -> subprocess.Popen:
    options = {
        "stdin": subprocess.DEVNULL,
        "env": os.environ.copy(),
        "close_fds": True,
    }
    if os.name == "nt":
        options["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        options["start_new_session"] = True
    return subprocess.Popen(list(command), **options)


def _stop_child(process: subprocess.Popen, timeout: float) -> None:
    """Request graceful shutdown, then force-reap the child before returning."""
    if process.poll() is not None:
        return
    try:
        if os.name == "nt" and hasattr(signal, "CTRL_BREAK_EVENT"):
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.terminate()
    except (AttributeError, OSError, ValueError):
        try:
            process.terminate()
        except OSError:
            pass
    try:
        process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=timeout)


def run_supervisor(
    config: SupervisorConfig,
    *,
    command: Sequence[str] | None = None,
    popen_factory: Callable[[Sequence[str]], subprocess.Popen] = _spawn_worker,
    health_probe: Callable[[SupervisorConfig], bool] = probe_health,
    stop_event: threading.Event | None = None,
    wait: Callable[[float], bool] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    process_stopper: Callable[[subprocess.Popen, float], None] = _stop_child,
) -> int:
    """Run and monitor the worker process; return nonzero after the restart budget is exhausted."""
    if command is not None and (
        isinstance(command, (str, bytes))
        or not isinstance(command, Sequence)
    ):
        raise ValueError("The supervised worker command must be a non-empty argument list.")
    if command is None:
        child_command = [sys.executable, "-m", "task_runtime.scripts.external_worker"]
    else:
        child_command = list(command)
    if not child_command or any(not isinstance(item, str) or not item for item in child_command):
        raise ValueError("The supervised worker command must be a non-empty argument list.")
    stop = stop_event or threading.Event()
    wait_for = wait or stop.wait
    restart_count = 0
    restart_delay = config.restart_initial_delay

    while not stop.is_set():
        try:
            process = popen_factory(child_command)
        except OSError:
            logger.exception("Could not start the Task Runtime worker process.")
            process = None

        if process is not None:
            started_at = monotonic()
            ready = False
            consecutive_failures = 0
            while not stop.is_set():
                exit_code = process.poll()
                if exit_code is not None:
                    logger.error("Task Runtime worker process exited with code %s.", exit_code)
                    break
                try:
                    healthy = bool(health_probe(config))
                except Exception:
                    logger.exception("Task Runtime worker health probe raised an exception.")
                    healthy = False
                if healthy:
                    ready = True
                    consecutive_failures = 0
                elif ready:
                    consecutive_failures += 1
                    if consecutive_failures >= config.failure_threshold:
                        logger.error("Task Runtime worker failed consecutive health probes.")
                        process_stopper(process, config.shutdown_timeout)
                        break
                elif monotonic() - started_at >= config.startup_timeout:
                    logger.error("Task Runtime worker did not become healthy before startup timeout.")
                    process_stopper(process, config.shutdown_timeout)
                    break
                wait_for(config.probe_interval)

            if stop.is_set():
                process_stopper(process, config.shutdown_timeout)
                return 0
            if process.poll() is None:
                process_stopper(process, config.shutdown_timeout)

        if stop.is_set():
            return 0
        restart_count += 1
        if config.max_restarts and restart_count > config.max_restarts:
            logger.critical("Task Runtime worker exhausted its restart budget.")
            return 1
        logger.warning(
            "Restarting Task Runtime worker after failure %s; next delay %.2f seconds.",
            restart_count,
            restart_delay,
        )
        wait_for(restart_delay)
        restart_delay = min(config.restart_max_delay, restart_delay * 2)

    return 0


def main() -> None:
    for package in ("fastapi", "uvicorn"):
        if importlib.util.find_spec(package) is None:
            raise SystemExit(
                "The Task Runtime HTTP extra is required. Install with: pip install '.[http]'"
            )
    if not any(
        os.environ.get(name, "").strip()
        for name in ("TASK_RUNTIME_TASK_LANES_JSON", "TASK_RUNTIME_TASK_HANDLERS_JSON")
    ):
        raise SystemExit(
            "Set TASK_RUNTIME_TASK_LANES_JSON or TASK_RUNTIME_TASK_HANDLERS_JSON "
            "before starting the Task Runtime process supervisor."
        )
    logging_level = os.environ.get("TASK_RUNTIME_LOG_LEVEL", "INFO").upper()
    logging.basicConfig(level=getattr(logging, logging_level, logging.INFO))
    config = SupervisorConfig.from_environment()
    stop_event = threading.Event()

    def request_stop(_signum, _frame) -> None:
        logger.info("Task Runtime process supervisor received a shutdown signal.")
        stop_event.set()

    previous_handlers = {}
    for signum in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[signum] = signal.signal(signum, request_stop)
    try:
        raise SystemExit(run_supervisor(config, stop_event=stop_event))
    finally:
        for signum, previous in previous_handlers.items():
            signal.signal(signum, previous)


if __name__ == "__main__":
    main()
