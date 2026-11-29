"""Read-only local ownership evidence for a native Runner listener."""
from __future__ import annotations

import ctypes
import math
import os
from ctypes import wintypes
from pathlib import Path
from typing import Literal

import psutil

from .autonomous_engineering_native_config import validate_native_state_root

LocalOwnership = Literal["verified", "not_found", "mismatch", "ambiguous", "unverifiable", "suspended"]
_LISTENER_NAMES = {"runner.listener", "runner.listener.exe"}


def _windows_process_user_sid(pid: int) -> bytes:
    """Read the kernel process token's user SID without resolving account names."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    security.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    security.OpenProcessToken.restype = wintypes.BOOL
    security.GetTokenInformation.argtypes = (
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
    )
    security.GetTokenInformation.restype = wintypes.BOOL
    security.GetLengthSid.argtypes = (wintypes.LPVOID,)
    security.GetLengthSid.restype = wintypes.DWORD

    process = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not process:
        raise ctypes.WinError(ctypes.get_last_error())
    token = wintypes.HANDLE()
    try:
        if not security.OpenProcessToken(process, 0x0008, ctypes.byref(token)):  # TOKEN_QUERY
            raise ctypes.WinError(ctypes.get_last_error())
        size = wintypes.DWORD()
        security.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))  # TokenUser
        if ctypes.get_last_error() != 122 or not 0 < size.value <= 4096:  # ERROR_INSUFFICIENT_BUFFER
            raise OSError("Could not size user token information.")
        buffer = ctypes.create_string_buffer(size.value)
        if not security.GetTokenInformation(token, 1, buffer, size.value, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        # TOKEN_USER begins with SID_AND_ATTRIBUTES, whose first member is PSID.
        sid = ctypes.cast(buffer, ctypes.POINTER(wintypes.LPVOID)).contents.value
        length = security.GetLengthSid(sid) if sid else 0
        if not length:
            raise OSError("Could not read user token SID.")
        return ctypes.string_at(sid, length)
    finally:
        if token:
            kernel.CloseHandle(token)
        kernel.CloseHandle(process)


def _windows_directory_owner_sid(path: Path) -> bytes:
    """Read the native state directory owner without resolving account names."""
    security = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    output = ctypes.POINTER(wintypes.LPVOID)
    security.GetNamedSecurityInfoW.argtypes = (
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, output, output, output, output, output,
    )
    security.GetNamedSecurityInfoW.restype = wintypes.DWORD
    security.GetLengthSid.argtypes = (wintypes.LPVOID,)
    security.GetLengthSid.restype = wintypes.DWORD
    kernel.LocalFree.argtypes = (wintypes.HANDLE,)
    kernel.LocalFree.restype = wintypes.HANDLE

    owner = wintypes.LPVOID()
    descriptor = wintypes.LPVOID()
    try:
        code = security.GetNamedSecurityInfoW(
            str(path), 1, 1, ctypes.byref(owner), None, None, None, ctypes.byref(descriptor),
        )  # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION
        if code:
            raise ctypes.WinError(code)
        length = security.GetLengthSid(owner) if owner else 0
        if not length:
            raise OSError("Could not read native state directory owner SID.")
        return ctypes.string_at(owner, length)
    finally:
        if descriptor:
            kernel.LocalFree(descriptor)


def _same_process_user(process: psutil.Process) -> bool:
    if os.name == "nt":
        return _windows_process_user_sid(process.pid) == _windows_process_user_sid(os.getpid())
    return process.uids().effective == os.geteuid()


def _matches_native_environment(process: psutil.Process, state_root: Path) -> bool:
    # Read this only after the OS same-user check. Keep just the two settings
    # needed for the comparison; never return or log the process environment.
    environment = process.environ()
    backend = environment.get("AUTONOMOUS_ENGINEERING_STATE_BACKEND", "")
    configured = environment.get("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", "").strip()
    del environment
    if configured:
        path = Path(os.path.expandvars(configured))
        if not path.is_absolute():
            return False
        expected_root = path.resolve()
    else:
        from platformdirs import user_data_path
        expected_root = (
            Path(user_data_path("PersonalAIAssistant", appauthor=False))
            / "autonomous-engineering"
        ).resolve()
    return backend.strip().casefold() == "native" and expected_root == state_root


def _inspect_listener(process: psutil.Process, state_root: Path) -> LocalOwnership:
    try:
        started_at = process.create_time()
        if not math.isfinite(started_at) or started_at <= 0:
            return "unverifiable"
        if Path(process.exe()).name.casefold() not in _LISTENER_NAMES or not _same_process_user(process):
            return "mismatch"
        if not process.is_running():
            return "not_found"
        if process.status() in {psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD}:
            return "not_found"
        if not _matches_native_environment(process, state_root):
            return "mismatch"
        # Reopen by PID after all observations so psutil cannot reuse the first
        # object's cached creation time when checking for PID reuse.
        fresh = psutil.Process(process.pid)
        if fresh.create_time() != started_at or not fresh.is_running():
            return "unverifiable"
        status = fresh.status()
        if status in {psutil.STATUS_ZOMBIE, psutil.STATUS_DEAD}:
            return "not_found"
        if status in {psutil.STATUS_STOPPED, psutil.STATUS_TRACING_STOP}:
            return "suspended"
        return "verified"
    except psutil.NoSuchProcess:
        return "not_found"
    except (psutil.Error, OSError, RuntimeError, ValueError):
        return "unverifiable"


def native_runner_status(state_root_provider) -> dict[str, bool | LocalOwnership]:
    """Report local listener ownership without granting workflow capability."""
    try:
        state_root = state_root_provider()
        validate_native_state_root(state_root)
        state_root = state_root.resolve(strict=True)
        if os.name == "nt" and _windows_directory_owner_sid(state_root) != _windows_process_user_sid(os.getpid()):
            return {"running": False, "process_detected": False, "local_ownership": "mismatch"}
    except (OSError, RuntimeError, ValueError):
        return {"running": False, "process_detected": False, "local_ownership": "unverifiable"}

    try:
        evidence = [
            _inspect_listener(process, state_root)
            for process in psutil.process_iter(["name"])
            if (process.info.get("name") or "").casefold() in _LISTENER_NAMES
        ]
    except (psutil.Error, OSError, RuntimeError, ValueError):
        return {"running": False, "process_detected": False, "local_ownership": "unverifiable"}
    # A second live listener can accept a queued job under another identity
    # or state root, even when one listener matches this UI exactly.
    live_candidates = sum(item in {"verified", "suspended", "mismatch"} for item in evidence)
    if live_candidates > 1:
        ownership = "ambiguous"
    elif "unverifiable" in evidence:
        ownership = "unverifiable"
    elif "verified" in evidence:
        ownership = "verified"
    elif "suspended" in evidence:
        ownership = "suspended"
    elif "mismatch" in evidence:
        ownership = "mismatch"
    else:
        ownership = "not_found"
    return {
        "running": ownership == "verified",
        "process_detected": any(item != "not_found" for item in evidence),
        "local_ownership": ownership,
    }



def _configured_runner_root() -> Path:
    from platformdirs import user_data_path

    user_data_root = Path(user_data_path("PersonalAIAssistant", appauthor=False)).resolve()
    configured = os.getenv("AUTONOMOUS_ENGINEERING_RUNNER_ROOT", "").strip()
    root = (
        Path(os.path.expandvars(configured))
        if configured
        else user_data_root / "actions-runner"
    )
    if not root.is_absolute():
        raise RuntimeError("مسیر Runner باید مطلق باشد.")
    root = root.resolve()
    try:
        root.relative_to(user_data_root)
    except ValueError as exc:
        raise RuntimeError("پوشه Runner باید داخل فضای دادهٔ کاربر فعلی باشد.") from exc
    if not root.exists():
        return root
    info = root.lstat()
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    ):
        raise RuntimeError("مسیر Runner باید یک پوشه واقعی و بدون symlink باشد.")
    if os.name == "nt":
        if _windows_directory_owner_sid(root) != _windows_process_user_sid(os.getpid()):
            raise PermissionError("پوشه Runner متعلق به حساب تعاملی فعلی نیست.")
    elif info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise PermissionError("پوشه Runner باید متعلق به کاربر فعلی و غیرقابل‌نوشتن برای سایر کاربران باشد.")
    return root.resolve(strict=True)


def _runner_launch_command(root: Path) -> list[str]:
    import shutil

    configuration = root / ".runner"
    if not configuration.is_file() or configuration.is_symlink():
        raise RuntimeError("این پوشه با GitHub Actions Runner پیکربندی نشده است؛ فایل .runner موجود نیست.")
    try:
        saved = __import__("json").loads(configuration.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError) as exc:
        raise RuntimeError("پیکربندی Runner قابل خواندن نیست.") from exc
    labels = saved.get("labels", []) if isinstance(saved, dict) else []
    names = {
        str(item.get("name", "")).casefold() if isinstance(item, dict) else str(item).casefold()
        for item in labels
    } if isinstance(labels, list) else set()
    required = {"self-hosted", "windows", "x64", "ollama", "autonomous-state-owner"}
    if not required.issubset(names):
        raise RuntimeError("برچسب‌های Runner با Workflow مهندسی مطابقت ندارند.")
    if os.name == "nt":
        script = root / "run.cmd"
        listener = root / "bin" / "Runner.Listener.exe"
        command_shell = shutil.which("cmd.exe") or str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "cmd.exe")
        if not script.is_file() or not listener.is_file() or not Path(command_shell).is_file():
            raise RuntimeError("فایل‌های اجرای Windows Runner کامل نیستند.")
        return [command_shell, "/d", "/s", "/c", str(script)]
    script = root / "run.sh"
    listener = root / "bin" / "Runner.Listener"
    if not script.is_file() or not listener.is_file():
        raise RuntimeError("فایل‌های اجرای POSIX Runner کامل نیستند.")
    return ["/bin/bash", str(script)]


def _repository_slug() -> str:
    import re
    import subprocess

    repository_root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        ["git", "-C", str(repository_root), "remote", "get-url", "origin"],
        text=True, capture_output=True, timeout=8, check=False, shell=False,
    )
    remote = (result.stdout or "").strip()
    match = re.search(r"github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?$", remote)
    if result.returncode != 0 or not match:
        raise RuntimeError("مخزن GitHub از remote با نام origin قابل تشخیص نیست.")
    return match.group(1)


def provision_native_runner() -> Path:
    """Install and register an official self-hosted Runner under the current user."""
    import hashlib
    import json
    import re
    import shutil
    import subprocess
    import urllib.request
    import zipfile

    root = _configured_runner_root()
    if (root / ".runner").is_file():
        _runner_launch_command(root)
        return root
    root.parent.mkdir(parents=True, exist_ok=True)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()) and not (root / "config.cmd").is_file():
        raise RuntimeError("پوشه Runner خالی نیست اما نصب قابل‌استفاده‌ای در آن وجود ندارد.")

    gh = shutil.which("gh")
    if not gh:
        raise RuntimeError("GitHub CLI برای حساب فعلی نصب یا در PATH نیست.")
    auth = subprocess.run(
        [gh, "auth", "status", "--hostname", "github.com"],
        text=True, capture_output=True, timeout=15, check=False, shell=False,
    )
    if auth.returncode != 0:
        raise RuntimeError("GitHub CLI برای حساب فعلی احراز هویت نشده است.")
    repository = _repository_slug()
    token_result = subprocess.run(
        [gh, "api", "--method", "POST", f"repos/{repository}/actions/runners/registration-token", "--jq", ".token"],
        text=True, capture_output=True, timeout=20, check=False, shell=False,
    )
    token = (token_result.stdout or "").strip()
    if token_result.returncode != 0 or not token or "\n" in token or len(token) > 500:
        raise RuntimeError("گرفتن Registration Token از GitHub ناموفق بود؛ مجوز Administration: write لازم است.")

    config = root / "config.cmd"
    if not config.is_file():
        request = urllib.request.Request(
            "https://api.github.com/repos/actions/runner/releases/latest",
            headers={"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"},
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                release = json.loads(response.read(2_000_000).decode("utf-8"))
        except (OSError, ValueError, UnicodeError) as exc:
            raise RuntimeError("اطلاعات انتشار رسمی GitHub Runner دریافت نشد.") from exc
        assets = release.get("assets", []) if isinstance(release, dict) else []
        asset = next(
            (item for item in assets if isinstance(item, dict)
             and re.fullmatch(r"actions-runner-win-x64-[0-9.]+\.zip", str(item.get("name", "")))
             and re.fullmatch(r"sha256:[0-9a-fA-F]{64}", str(item.get("digest", "")))),
            None,
        )
        if asset is None:
            raise RuntimeError("انتشار رسمی Runner فایل Windows x64 دارای SHA-256 معتبر ندارد.")
        asset_url = str(asset.get("browser_download_url", ""))
        if not asset_url.startswith("https://github.com/actions/runner/releases/download/"):
            raise RuntimeError("نشانی بسته Runner خارج از میزبان رسمی GitHub است.")
        download = urllib.request.Request(asset_url)
        archive_path = root.parent / (".runner-" + os.urandom(8).hex() + ".zip")
        try:
            digest = hashlib.sha256()
            total = 0
            with urllib.request.urlopen(download, timeout=180) as response, archive_path.open("xb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 300 * 1024 * 1024:
                        raise RuntimeError("فایل Runner از سقف حجم مجاز عبور کرد.")
                    digest.update(chunk)
                    output.write(chunk)
            expected = str(asset["digest"]).split(":", 1)[1].lower()
            if digest.hexdigest() != expected:
                raise RuntimeError("SHA-256 بسته رسمی GitHub Runner مطابقت ندارد.")
            with zipfile.ZipFile(archive_path) as archive:
                entries = archive.infolist()
                if len(entries) > 10_000 or sum(item.file_size for item in entries) > 1024 * 1024 * 1024:
                    raise RuntimeError("بسته Runner از سقف تعداد فایل یا حجم استخراج عبور کرد.")
                for item in entries:
                    destination = (root / item.filename).resolve()
                    try:
                        destination.relative_to(root.resolve())
                    except ValueError as exc:
                        raise RuntimeError("بسته Runner شامل مسیر خروج از پوشه نصب است.") from exc
                    mode = item.external_attr >> 16
                    if mode & 0o170000 == 0o120000:
                        raise RuntimeError("بسته Runner شامل symbolic link غیرمجاز است.")
                archive.extractall(root)
        finally:
            archive_path.unlink(missing_ok=True)

    if not config.is_file() or not (root / "run.cmd").is_file() or not (root / "bin" / "Runner.Listener.exe").is_file():
        raise RuntimeError("بسته Runner پس از استخراج ساختار مورد انتظار را ندارد.")

    computer = re.sub(r"[^A-Za-z0-9_.-]", "-", os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "local")
    runner_name = (computer[:40] + "-paa-" + os.urandom(3).hex()).strip("-.")
    command_line = subprocess.list2cmdline([
        str(config), "--unattended", "--url", f"https://github.com/{repository}",
        "--token", token, "--name", runner_name,
        "--labels", "ollama,autonomous-state-owner", "--work", "_work",
    ])
    shell = shutil.which("cmd.exe") or str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "System32" / "cmd.exe")
    secret = token
    try:
        result = subprocess.run(
            [shell, "/d", "/s", "/c", command_line],
            cwd=root, text=True, capture_output=True, timeout=180,
            check=False, shell=False,
        )
    finally:
        token = ""
        token_result = None
    if result.returncode != 0 or not (root / ".runner").is_file():
        detail = ((result.stdout or "") + "\n" + (result.stderr or "")).replace(secret, "[redacted]")[-1000:]
        secret = ""
        raise RuntimeError("ثبت Runner ناموفق بود. " + detail)
    secret = ""
    _runner_launch_command(root)
    return root


def start_native_runner() -> dict[str, object]:
    """Provision and start the official GitHub listener as the interactive user."""
    import subprocess
    import time

    current = native_runner_status(
        lambda: __import__(
            "app.autonomous_engineering_state", fromlist=["execution_state_directory"]
        ).execution_state_directory()
    )
    if current.get("local_ownership") == "verified":
        return {"started": False, "already_running": True, "ownership": "verified"}
    if current.get("local_ownership") not in {"not_found"}:
        raise RuntimeError("وضعیت Runner مبهم یا متعلق به فرایند دیگری است؛ برای جلوگیری از اجرای موازی، شروع متوقف شد.")

    root = provision_native_runner()
    command = _runner_launch_command(root)
    environment = dict(os.environ)
    environment["AUTONOMOUS_ENGINEERING_STATE_BACKEND"] = "native"
    options: dict[str, object] = {
        "cwd": str(root),
        "env": environment,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        options["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        options["start_new_session"] = True

    try:
        process = subprocess.Popen(command, **options)
    except OSError as exc:
        raise RuntimeError(f"اجرای Runner ناموفق بود ({type(exc).__name__}).") from exc

    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"فرایند راه‌انداز Runner با کد {process.returncode} متوقف شد.")
        status = native_runner_status(
            lambda: __import__(
                "app.autonomous_engineering_state", fromlist=["execution_state_directory"]
            ).execution_state_directory()
        )
        if status.get("local_ownership") == "verified":
            return {"started": True, "already_running": False, "ownership": "verified"}
        if status.get("local_ownership") not in {"not_found"}:
            raise RuntimeError("مالکیت فرایند Runner پس از شروع قابل تأیید نیست؛ اجرای جدید متوقف شد.")
        time.sleep(0.25)

    raise TimeoutError("Runner در مهلت ۲۰ ثانیه‌ای به وضعیت آماده نرسید.")
