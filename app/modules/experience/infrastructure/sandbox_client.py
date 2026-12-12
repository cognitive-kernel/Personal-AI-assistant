"""Experience-owned consent client and isolated Docker execution adapter.

Experience does not import Sandbox or Host Python code. It reads the current
explicit Sandbox consent over HTTP contract v1 and executes its own test
harness in a digest-pinned, no-network container.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


_IMAGE_REF = re.compile(
    r"^(?:python:[A-Za-z0-9._-]+|docker[.]io/library/python:[A-Za-z0-9._-]+)@sha256:[0-9a-f]{64}$"
)
_OUTPUT_LIMIT = 65536
_MAX_RESPONSE_BYTES = 16384


class SandboxUnavailable(RuntimeError):
    """Sandbox consent, configuration, or the local container runtime is unavailable."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _consent_origin() -> str | None:
    enabled = os.environ.get("EXPERIENCE_SANDBOX_ENABLED", "true").strip().casefold()
    if enabled in {"0", "false", "no", "off", "disabled"}:
        return None
    raw = os.environ.get(
        "EXPERIENCE_SANDBOX_API_BASE_URL",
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


def get_consent_status() -> dict[str, Any] | None:
    """Return a validated Sandbox consent status, or None when disabled/unavailable."""
    origin = _consent_origin()
    if origin is None:
        return None
    token = os.environ.get("SANDBOX_API_TOKEN", "").strip()
    headers = {
        "Accept": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    request = Request(f"{origin}/api/sandbox/consent", headers=headers, method="GET")
    try:
        with build_opener(_NoRedirect()).open(request, timeout=2.0) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return None
        value = json.loads(raw.decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError, UnicodeError, ValueError):
        return None
    if (
        not isinstance(value, dict)
        or value.get("contract_version") != 1
        or not isinstance(value.get("consent"), dict)
        or type(value.get("runtime_configured")) is not bool
        or type(value.get("execution_enabled")) is not bool
        or type(value["consent"].get("enabled")) is not bool
    ):
        return None
    return value


def is_enabled() -> bool:
    """True only while Sandbox reports current explicit consent and an available runner."""
    status = get_consent_status()
    return bool(status and status.get("execution_enabled") is True and status["consent"].get("enabled") is True)


def is_valid_image_reference(value: str) -> bool:
    """Require an official Python image pinned by immutable digest."""
    return isinstance(value, str) and bool(_IMAGE_REF.fullmatch(value.strip()))


def _docker_executable() -> Path:
    raw = (
        os.environ.get("EXPERIENCE_SANDBOX_DOCKER_EXECUTABLE", "").strip()
        or os.environ.get("SANDBOX_DOCKER_EXECUTABLE", "").strip()
    )
    if not raw:
        return Path()
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute() or not candidate.is_file() or candidate.is_symlink():
        return Path()
    return candidate.resolve()


def is_configured() -> bool:
    image = os.environ.get(
        "EXPERIENCE_SANDBOX_TEST_IMAGE",
        os.environ.get("SANDBOX_TEST_IMAGE", ""),
    ).strip()
    return bool(
        is_enabled()
        and is_valid_image_reference(image)
        and _docker_executable().is_file()
    )


def _bounded_output(value: bytes) -> tuple[str, bool]:
    overflow = len(value) > _OUTPUT_LIMIT
    return value[:_OUTPUT_LIMIT].decode("utf-8", errors="replace"), overflow


def run_test_harness(
    source_code: str,
    *,
    timeout_seconds: int = 10,
    max_output_bytes: int = 32768,
    task_context: Any | None = None,
) -> dict[str, Any]:
    """Run a bounded harness in a read-only, no-network, capability-dropped container."""
    if not isinstance(source_code, str) or not source_code.strip():
        raise ValueError("source_code must be non-empty text.")
    encoded = source_code.encode("utf-8")
    if len(encoded) > 65536 or b"\x00" in encoded:
        raise ValueError("source_code exceeds the 64 KiB limit or contains NUL characters.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 120:
        raise ValueError("timeout_seconds must be between 1 and 120.")
    if isinstance(max_output_bytes, bool) or not isinstance(max_output_bytes, int) or not 1024 <= max_output_bytes <= _OUTPUT_LIMIT:
        raise ValueError("max_output_bytes must be between 1024 and 65536.")
    if not is_enabled():
        raise SandboxUnavailable("Sandbox consent or runtime is unavailable.")
    executable = _docker_executable()
    if not executable.is_file():
        raise SandboxUnavailable("Configure an absolute Docker executable path.")
    image = os.environ.get(
        "EXPERIENCE_SANDBOX_TEST_IMAGE",
        os.environ.get("SANDBOX_TEST_IMAGE", ""),
    ).strip()
    if not is_valid_image_reference(image):
        raise SandboxUnavailable("Configure an official Python test image pinned by SHA-256 digest.")

    source_sha256 = hashlib.sha256(encoded).hexdigest()
    with tempfile.TemporaryDirectory(prefix="experience-test-") as directory:
        workspace = Path(directory).resolve()
        source_path = workspace / "test_harness.py"
        source_path.write_bytes(encoded)
        source_path.chmod(0o400)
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
            "--mount", f"type=bind,src={workspace},dst=/workspace,readonly",
            "--workdir", "/workspace",
            "--env", "HOME=/tmp",
            "--env", "PYTHONDONTWRITEBYTECODE=1",
            image, "python", "-I", "/workspace/test_harness.py",
        ]
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, shell=False, close_fds=True,
            )
        except OSError as exc:
            raise SandboxUnavailable("Docker could not be started.") from exc
        try:
            last_consent_check = started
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
                        return {
                            "execution_status": "timed_out",
                            "exit_code": process.returncode,
                            "duration_ms": int((time.monotonic() - started) * 1000),
                            "stdout": out,
                            "stderr": err,
                            "source_sha256": source_sha256,
                            "image": image,
                        }
                    if time.monotonic() - last_consent_check >= 0.5:
                        last_consent_check = time.monotonic()
                        if task_context is not None:
                            try:
                                task_status = task_context.control_status()
                            except Exception:
                                task_status = "lease_unavailable"
                            if task_status != "running":
                                process.kill()
                                stdout, stderr = process.communicate()
                                out, _ = _bounded_output(stdout)
                                err, _ = _bounded_output(stderr)
                                return {
                                    "execution_status": "task_interrupted",
                                    "exit_code": process.returncode,
                                    "duration_ms": int((time.monotonic() - started) * 1000),
                                    "stdout": out,
                                    "stderr": err,
                                    "source_sha256": source_sha256,
                                    "image": image,
                                }
                        if not is_enabled():
                            process.kill()
                            stdout, stderr = process.communicate()
                            out, _ = _bounded_output(stdout)
                            err, _ = _bounded_output(stderr)
                            return {
                                "execution_status": "consent_revoked",
                                "exit_code": process.returncode,
                                "duration_ms": int((time.monotonic() - started) * 1000),
                                "stdout": out,
                                "stderr": err,
                                "source_sha256": source_sha256,
                                "image": image,
                            }
            out, out_overflow = _bounded_output(stdout)
            err, err_overflow = _bounded_output(stderr)
            total_output = len(stdout) + len(stderr)
            duration = int((time.monotonic() - started) * 1000)
            if total_output > max_output_bytes or out_overflow or err_overflow:
                status = "output_limit_exceeded"
            else:
                status = "succeeded" if process.returncode == 0 else "failed"
            return {
                "execution_status": status,
                "exit_code": process.returncode,
                "duration_ms": duration,
                "stdout": out,
                "stderr": err,
                "source_sha256": source_sha256,
                "image": image,
            }
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


__all__ = [
    "SandboxUnavailable", "get_consent_status", "is_enabled", "is_configured",
    "is_valid_image_reference", "run_test_harness",
]
