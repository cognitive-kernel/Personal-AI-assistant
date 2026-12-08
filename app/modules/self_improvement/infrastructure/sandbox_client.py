"""Self Improvement-owned Sandbox consent and isolated Docker execution adapter.

This adapter never imports Host or Sandbox Python code. Consent is queried over
Sandbox HTTP contract v1; candidate code is executed in a separately configured,
digest-pinned, no-network container.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_IMAGE_REF = re.compile(
    r"^(?:python|docker[.]io/library/python):[A-Za-z0-9._-]+@sha256:[0-9a-f]{64}$"
)
_MAX_RESPONSE_BYTES = 16 * 1024
_OUTPUT_LIMIT = 64 * 1024
_CONSENT_TIMEOUT_SECONDS = 2.0


class SandboxUnavailable(RuntimeError):
    """The optional Sandbox consent API or local container runtime is unavailable."""


@dataclass(frozen=True)
class ExecutionResult:
    status: str
    exit_code: int | None
    duration_ms: int
    stdout: str = ""
    stderr: str = ""
    reason: str | None = None


# Stable public result name used by module clients and compatibility tests.
SandboxResult = ExecutionResult


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _enabled_by_configuration() -> bool:
    value = os.environ.get("SELF_IMPROVEMENT_SANDBOX_ENABLED", "true").strip().lower()
    return value in {"1", "true", "yes", "on"}


def _sandbox_origin() -> str | None:
    raw = os.environ.get(
        "SELF_IMPROVEMENT_SANDBOX_API_BASE_URL",
        os.environ.get("SANDBOX_API_BASE_URL", "http://127.0.0.1:8000"),
    ).strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"} or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment
        ):
            return None
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.casefold() == "localhost"
        if parsed.scheme == "http" and not loopback:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def _headers() -> dict[str, str]:
    token = os.environ.get("SANDBOX_API_TOKEN", "").strip()
    return {
        "Accept": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }


def get_consent_status() -> dict[str, Any] | None:
    """Return a validated Sandbox consent response, or None when unavailable."""
    if not _enabled_by_configuration():
        return None
    origin = _sandbox_origin()
    if origin is None:
        return None
    request = Request(f"{origin}/api/sandbox/consent", headers=_headers(), method="GET")
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_CONSENT_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return None
        value = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, OSError, TimeoutError, UnicodeError, ValueError):
        return None
    if (
        not isinstance(value, dict)
        or value.get("contract_version") != 1
        or not isinstance(value.get("consent"), dict)
        or type(value.get("runtime_configured")) is not bool
        or type(value.get("execution_enabled")) is not bool
    ):
        return None
    return value


def is_enabled() -> bool:
    """True only when Sandbox reports current explicit consent and a configured runtime."""
    status = get_consent_status()
    return bool(status and status.get("execution_enabled") is True)


def is_valid_test_image_reference(value: str) -> bool:
    """Accept only the official Python image pinned to an immutable SHA-256 digest."""
    return isinstance(value, str) and bool(_IMAGE_REF.fullmatch(value.strip()))


def _docker_executable() -> Path:
    raw = (
        os.environ.get("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", "").strip()
        or os.environ.get("SANDBOX_DOCKER_EXECUTABLE", "").strip()
    )
    path = Path(raw).expanduser() if raw else Path()
    if not raw or not path.is_absolute() or not path.is_file():
        raise SandboxUnavailable("Configure an existing absolute Docker executable path.")
    return path


def _workspace(path: str | Path) -> Path:
    source = Path(path).expanduser()
    if source.is_symlink():
        raise SandboxUnavailable("Candidate workspace cannot be a symbolic link.")
    try:
        root = source.resolve(strict=True)
    except OSError as exc:
        raise SandboxUnavailable("Candidate workspace is unavailable.") from exc
    if not root.is_dir():
        raise SandboxUnavailable("Candidate workspace must be a regular directory.")
    return root


def _bounded_output(value: bytes) -> tuple[str, bool]:
    overflow = len(value) > _OUTPUT_LIMIT
    return value[:_OUTPUT_LIMIT].decode("utf-8", errors="replace"), overflow


def _run_workspace(
    workspace: str | Path,
    *,
    image: str,
    command: list[str],
    timeout_seconds: int,
    max_output_bytes: int,
) -> ExecutionResult:
    if not is_enabled():
        return ExecutionResult("unavailable", None, 0, reason="Sandbox consent or runtime is unavailable.")
    if not is_valid_test_image_reference(image):
        return ExecutionResult("unavailable", None, 0, reason="A digest-pinned official Python image is required.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 180:
        raise ValueError("timeout_seconds must be between 1 and 180.")
    if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) or not 1024 <= max_output_bytes <= _OUTPUT_LIMIT:
        raise ValueError("max_output_bytes must be between 1024 and 65536.")
    executable = _docker_executable()
    root = _workspace(workspace)
    args = [
        str(executable), "run", "--rm",
        "--network", "none",
        "--read-only",
        "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--pids-limit", "64",
        "--memory", "1g",
        "--cpus", "2",
        "--user", "65532:65532",
        "--mount", f"type=bind,src={root},dst=/workspace,readonly",
        "--workdir", "/workspace",
        "--env", "HOME=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        image,
        *command,
    ]
    started = time.monotonic()
    last_consent_check = started
    try:
        process = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, shell=False, close_fds=True,
        )
    except OSError:
        return ExecutionResult("unavailable", None, 0, reason="Docker could not be started.")
    try:
        while True:
            try:
                stdout, stderr = process.communicate(timeout=0.25)
                break
            except subprocess.TimeoutExpired:
                elapsed = time.monotonic() - started
                if elapsed >= timeout_seconds:
                    process.kill()
                    stdout, stderr = process.communicate()
                    out, _ = _bounded_output(stdout)
                    err, _ = _bounded_output(stderr)
                    return ExecutionResult(
                        "timed_out", process.returncode,
                        int((time.monotonic() - started) * 1000), out, err,
                        "Container execution exceeded its time limit.",
                    )
                # Re-check revocable user consent while untrusted candidate code is running.
                if time.monotonic() - last_consent_check >= 0.5:
                    last_consent_check = time.monotonic()
                    if not is_enabled():
                        process.kill()
                        stdout, stderr = process.communicate()
                        out, _ = _bounded_output(stdout)
                        err, _ = _bounded_output(stderr)
                        return ExecutionResult(
                            "unavailable", process.returncode,
                            int((time.monotonic() - started) * 1000), out, err,
                            "Sandbox consent was revoked or became unavailable.",
                        )
        out, out_overflow = _bounded_output(stdout)
        err, err_overflow = _bounded_output(stderr)
        duration = int((time.monotonic() - started) * 1000)
        if len(stdout) + len(stderr) > max_output_bytes or out_overflow or err_overflow:
            return ExecutionResult("output_limit_exceeded", process.returncode, duration, out, err, "Container output exceeded the configured limit.")
        return ExecutionResult(
            "succeeded" if process.returncode == 0 else "failed",
            process.returncode, duration, out, err,
            None if process.returncode == 0 else "Container command returned a non-zero exit code.",
        )
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def run_workspace_syntax_check(
    workspace: str | Path,
    *,
    docker_executable: str,
    image: str,
    timeout_seconds: int = 60,
    max_output_bytes: int = 16384,
) -> ExecutionResult:
    """Parse tracked application/test Python files in a read-only no-network container."""
    if docker_executable:
        configured = os.environ.get("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", "")
        if configured and str(Path(configured).expanduser()) != docker_executable:
            raise SandboxUnavailable("Conflicting Docker executable configuration.")
    script = (
        "import ast,json,pathlib,sys; root=pathlib.Path('/workspace'); files=[]; "
        "[(files.append(p)) for base in ('app','tests') if (root/base).is_dir() "
        "for p in (root/base).rglob('*.py') if not p.is_symlink()]; "
        "[(ast.parse(p.read_text(encoding='utf-8'),filename=str(p))) for p in files]; "
        "print(json.dumps({'status':'passed','files_checked':len(files)}))"
    )
    return _run_workspace(
        workspace, image=image, command=["python", "-I", "-c", script],
        timeout_seconds=timeout_seconds, max_output_bytes=max_output_bytes,
    )


def run_workspace_tests(
    workspace: str | Path,
    *,
    docker_executable: str,
    image: str,
    timeout_seconds: int = 120,
    max_output_bytes: int = 65536,
) -> ExecutionResult:
    """Run the candidate project's tests in a read-only, no-network container."""
    if docker_executable:
        configured = os.environ.get("SELF_IMPROVEMENT_DOCKER_EXECUTABLE", "")
        if configured and str(Path(configured).expanduser()) != docker_executable:
            raise SandboxUnavailable("Conflicting Docker executable configuration.")
    return _run_workspace(
        workspace, image=image,
        command=["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        timeout_seconds=timeout_seconds, max_output_bytes=max_output_bytes,
    )


__all__ = [
    "ExecutionResult", "SandboxUnavailable", "get_consent_status", "is_enabled",
    "is_valid_test_image_reference", "run_workspace_syntax_check", "run_workspace_tests",
]
