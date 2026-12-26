"""Run Codex through a loopback proxy that keeps provider credentials out of tool env."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

try:
    from .autonomous_engineering_provider_config import resolve_provider_environment
except ImportError:
    from autonomous_engineering_provider_config import resolve_provider_environment


ROOT = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd()).resolve()
MAX_REQUEST_BYTES = 32 * 1024 * 1024
_HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailer", "transfer-encoding", "upgrade", "host",
}


def build_codex_environment(
    source: dict[str, str], local_proxy_url: str,
) -> tuple[dict[str, str], str]:
    """Return a child environment without any provider or GitHub credentials."""
    child = dict(source)
    api_key = child.pop("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY", "")
    for name in tuple(child):
        upper = name.upper()
        if (
            any(marker in upper for marker in ("TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "API_KEY"))
            or upper.startswith(("GITHUB_", "ACTIONS_", "GH_", "RUNNER_"))
        ):
            child.pop(name, None)
    child["AUTONOMOUS_ENGINEERING_PROVIDER"] = "cloud-proxy"
    child["AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL"] = local_proxy_url.rstrip("/") + "/v1"
    child["AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY"] = "true"
    child.pop("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV", None)
    return child, api_key



def build_local_codex_environment(
    source: dict[str, str], base_url: str, wire_api: str,
) -> dict[str, str]:
    """Run Codex against runner-local Ollama without provider credentials."""
    child = dict(source)
    for name in tuple(child):
        upper = name.upper()
        if (
            any(marker in upper for marker in ("TOKEN", "SECRET", "PASSWORD", "CREDENTIAL", "API_KEY"))
            or upper.startswith(("GITHUB_", "ACTIONS_", "GH_", "RUNNER_"))
        ):
            child.pop(name, None)
    child["AUTONOMOUS_ENGINEERING_PROVIDER"] = "ollama-local"
    child["AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL"] = base_url
    child["AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API"] = wire_api
    child.pop("AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY", None)
    child.pop("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV", None)
    return child


def build_isolated_agent_command(
    agent_user: str,
    command: list[str],
    environment: dict[str, str],
) -> list[str]:
    """Build a sudo user-switch command with an explicit, credential-filtered environment."""
    if not agent_user or any(character.isspace() for character in agent_user):
        raise SystemExit("The isolated cloud-agent user name is invalid.")
    sudo_path = shutil.which("sudo")
    env_path = shutil.which("env")
    if not sudo_path or not env_path:
        raise SystemExit("Cloud task execution requires sudo and env for the isolated POSIX user boundary.")
    assignments: list[str] = []
    for name, value in sorted(environment.items()):
        if not name or "=" in name or "\\x00" in name or "\\x00" in value:
            raise SystemExit("The isolated cloud-agent environment contains an invalid entry.")
        assignments.append(f"{name}={value}")
    return [sudo_path, "--user", agent_user, "--", env_path, "-i", *assignments, *command]


def verify_local_ollama_model(base_url: str, model: str) -> None:
    """Fail closed unless the requested model is available on loopback Ollama."""
    parsed = urlsplit(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Cloud local inference must use the loopback Ollama endpoint.")
    endpoint = urlunsplit((parsed.scheme, parsed.netloc, "/api/tags", "", ""))
    try:
        with urllib.request.urlopen(endpoint, timeout=10) as response:
            payload = json.loads(response.read(2_000_000).decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError, json.JSONDecodeError) as exc:
        raise SystemExit("The GitHub runner's local Ollama service is not ready.") from exc
    available = {
        str(item.get("name", "")).strip()
        for item in payload.get("models", [])
        if isinstance(item, dict)
    }
    if model not in available:
        raise SystemExit(f"The selected Ollama model is not installed on this runner: {model}")


def upstream_request_url(upstream_base_url: str, request_target: str) -> str:
    upstream = urlsplit(upstream_base_url)
    request = urlsplit(request_target)
    if request.scheme or request.netloc or not request.path.startswith("/"):
        raise ValueError("The provider proxy accepts only origin-relative API paths.")
    normalized_path = request.path.removeprefix("/v1")
    if normalized_path not in {"/responses", "/chat/completions", "/models"}:
        raise ValueError("The provider proxy blocks API paths outside model inference and model discovery.")
    if not upstream.scheme == "https" or not upstream.hostname:
        raise ValueError("The upstream provider must use HTTPS.")
    upstream_prefix = upstream.path.rstrip("/") or "/v1"
    request_suffix = request.path[3:] if request.path.startswith("/v1") else request.path
    path = upstream_prefix + request_suffix
    return urlunsplit((upstream.scheme, upstream.netloc, path, request.query, ""))


def create_proxy_server(upstream_base_url: str, api_key: str) -> ThreadingHTTPServer:
    """Create a loopback-only streaming proxy; never log request or credential data."""

    class ProviderProxyHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, _format: str, *_args: object) -> None:
            return

        def _respond_error(self, status: int, message: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(message)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(message)
            self.close_connection = True

        def _forward(self) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._respond_error(400, b"Invalid request length.")
                return
            if length < 0 or length > MAX_REQUEST_BYTES:
                self._respond_error(413, b"Provider request exceeds the configured size limit.")
                return
            if self.command not in {"GET", "POST"}:
                self._respond_error(405, b"Provider proxy method is not allowed.")
                return
            request_path = urlsplit(self.path).path
            if (request_path == "/v1/models" and self.command != "GET") or (
                request_path in {"/v1/responses", "/v1/chat/completions"} and self.command != "POST"
            ):
                self._respond_error(405, b"Provider proxy method is not allowed for this endpoint.")
                return
            body = self.rfile.read(length) if length else None
            try:
                target = upstream_request_url(upstream_base_url, self.path)
                headers = {
                    name: value
                    for name, value in self.headers.items()
                    if name.casefold() not in _HOP_HEADERS
                    and name.casefold() != "content-length"
                    and not any(
                        marker in name.casefold()
                        for marker in ("authorization", "api-key", "token", "secret", "credential")
                    )
                }
                request = urllib.request.Request(
                    target,
                    data=body,
                    headers={**headers, "Authorization": "Bearer " + api_key, "Connection": "close"},
                    method=self.command,
                )
                class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self, *_args: object, **_kwargs: object):
                        return None
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler(),
                    NoRedirectHandler(),
                )
                try:
                    response = opener.open(request, timeout=600)
                except urllib.error.HTTPError as error_response:
                    response = error_response
                with response:
                    self.send_response(getattr(response, "status", getattr(response, "code", 200)))
                    for name, value in response.headers.items():
                        lowered = name.casefold()
                        if lowered in {
                            "content-type", "content-length", "content-encoding",
                            "cache-control", "retry-after", "x-request-id",
                            "openai-processing-ms", "openai-version",
                        }:
                            self.send_header(name, value)
                    self.send_header("Connection", "close")
                    self.end_headers()
                    while True:
                        chunk = response.read(64 * 1024)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        self.wfile.flush()
                self.close_connection = True
            except (urllib.error.URLError, OSError, ValueError):
                try:
                    self._respond_error(502, b"Configured model provider is temporarily unavailable.")
                except OSError:
                    self.close_connection = True

        do_GET = _forward
        do_POST = _forward

        def do_DELETE(self) -> None:
            self._respond_error(405, b"Provider proxy does not permit DELETE requests.")

        def do_OPTIONS(self) -> None:
            self._respond_error(405, b"Provider proxy does not permit OPTIONS requests.")

    server = ThreadingHTTPServer(("127.0.0.1", 0), ProviderProxyHandler)
    server.daemon_threads = True
    return server


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--run-attempt", default="1")
    parser.add_argument("--model", required=True)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--timeout-seconds", type=int, default=4800)
    args = parser.parse_args()

    upstream_config = resolve_provider_environment(os.environ)
    server = None
    thread = None
    if upstream_config["requires_auth"]:
        api_key = os.environ.pop("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY", "")
        if not api_key:
            raise SystemExit("The configured remote provider API key is missing from GitHub Actions Secrets.")
        server = create_proxy_server(str(upstream_config["base_url"]), api_key)
        thread = threading.Thread(target=server.serve_forever, name="autonomous-provider-proxy", daemon=True)
        thread.start()
        host, port = server.server_address
        child_env, _ = build_codex_environment(os.environ, f"http://{host}:{port}")
    else:
        if upstream_config["provider"] != "ollama-local":
            raise SystemExit("Unauthenticated cloud execution is supported only through runner-local Ollama.")
        verify_local_ollama_model(str(upstream_config["base_url"]), args.model)
        child_env = build_local_codex_environment(
            os.environ,
            str(upstream_config["base_url"]),
            str(upstream_config["wire_api"]),
        )

    try:
        agent_user = os.environ.get("AUTONOMOUS_ENGINEERING_AGENT_USER", "autonomous-agent").strip()
        agent_home = os.environ.get("AUTONOMOUS_ENGINEERING_AGENT_HOME", "").strip()
        if not agent_user or not agent_home or not Path(agent_home).is_dir():
            raise SystemExit("The isolated cloud-agent user and home directory must be provisioned by the trusted workflow.")
        if os.name != "posix":
            raise SystemExit("Cloud task execution requires an isolated POSIX user boundary.")
        child_env["HOME"] = agent_home
        child_env["USER"] = agent_user
        child_env["LOGNAME"] = agent_user
        child_env["TMPDIR"] = "/tmp"
        child_env["TEMP"] = "/tmp"
        progress_script = ROOT / "app" / "modules" / "autonomous_engineering" / "scripts" / "autonomous_engineering_progress.py"
        command = [
            sys.executable, str(progress_script), "codex",
            "--run-id", args.run_id,
            "--run-attempt", args.run_attempt,
            "--model", args.model,
            "--prompt", args.prompt,
            "--report", args.report,
            "--timeout-seconds", str(args.timeout_seconds),
        ]
        isolated_command = build_isolated_agent_command(agent_user, command, child_env)
        # sudo performs the user switch; env -i receives only the explicitly
        # filtered child environment. The sudo process itself gets no secrets.
        return subprocess.run(isolated_command, cwd=ROOT, env={}, check=False).returncode
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=5)


if __name__ == "__main__":
    raise SystemExit(main())
