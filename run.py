from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import venv
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
_configured_venv = os.environ.get("PAA_VENV_DIR", "").strip()
VENV_DIR = Path(_configured_venv).expanduser() if _configured_venv else ROOT / ".venv"
if not VENV_DIR.is_absolute():
    VENV_DIR = ROOT / VENV_DIR
VENV_DIR = VENV_DIR.resolve()
PREREQUISITES = ROOT / "prerequisites"
WHEELHOUSE = PREREQUISITES / "wheels"
INSTALLERS = PREREQUISITES / "installers"
CACHE_MANIFEST = PREREQUISITES / "manifest.json"
MIN_PYTHON = (3, 11)
DEFAULT_MODEL = "qwen2.5:7b"
DEFAULT_LEARNING_MODEL = "gpt-oss:20b"
_OLLAMA_RELEASE_API = "https://api.github.com/repos/ollama/ollama/releases/latest"
_OLLAMA_RELEASE_TAG = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+(?:[-+][A-Za-z0-9.-]+)?$")
_OLLAMA_LINUX_ASSET = re.compile(r"^ollama-linux-(?:amd64|arm64)(?:-rocm|-jetpack[56])?\.tar\.zst$")
_OLLAMA_ASSET_REDIRECT_HOSTS = frozenset({
    "github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
})


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects for the release metadata API."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _GitHubAssetRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Allow release downloads to use only GitHub's HTTPS asset hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        try:
            target = urllib.parse.urljoin(req.full_url, newurl)
            parsed = urllib.parse.urlsplit(target)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            return None
        if (
            parsed.scheme != "https"
            or (hostname or "").lower().rstrip(".") not in _OLLAMA_ASSET_REDIRECT_HOSTS
            or port not in {None, 443}
            or parsed.username is not None
            or parsed.password is not None
            or parsed.netloc.endswith(":")
        ):
            return None
        return super().redirect_request(req, fp, code, msg, headers, target)


def _latest_ollama_release_assets() -> dict[str, Any]:
    """Read the official latest release and require GitHub's SHA-256 asset digests."""
    request = urllib.request.Request(
        _OLLAMA_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Personal-AI-Assistant-installer",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=15) as response:
            raw = response.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise RuntimeError("پاسخ اطلاعات نسخهٔ Ollama بیش از ۲ مگابایت است.")
        release = json.loads(raw.decode("utf-8"))
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(
            f"دریافت اطلاعات نسخهٔ رسمی Ollama ناموفق بود ({type(exc).__name__})."
        ) from exc

    tag = release.get("tag_name") if isinstance(release, dict) else None
    assets = release.get("assets") if isinstance(release, dict) else None
    if (
        not isinstance(tag, str)
        or not _OLLAMA_RELEASE_TAG.fullmatch(tag)
        or release.get("draft") is True
        or release.get("prerelease") is True
        or not isinstance(assets, list)
    ):
        raise RuntimeError("ساختار آخرین انتشار رسمی Ollama معتبر نیست.")

    selected: dict[str, dict[str, Any]] = {}
    linux_assets = {
        item["name"]
        for item in assets
        if isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and _OLLAMA_LINUX_ASSET.fullmatch(item["name"])
    }
    selected_names = {"install.sh", "OllamaSetup.exe", "Ollama-darwin.zip"} | linux_assets
    for asset_name in sorted(selected_names):
        matches = [
            item for item in assets
            if isinstance(item, dict) and item.get("name") == asset_name
        ]
        if not matches:
            continue
        if len(matches) != 1:
            raise RuntimeError(f"دارایی {asset_name} در انتشار Ollama تکراری است.")
        item = matches[0]
        digest = item.get("digest")
        download_url = item.get("browser_download_url")
        if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-fA-F]{64}", digest):
            raise RuntimeError(f"انتشار Ollama برای {asset_name} هش SHA-256 معتبر ندارد.")
        expected_path = f"/ollama/ollama/releases/download/{tag}/{asset_name}"
        try:
            parsed_url = urllib.parse.urlsplit(download_url)
            port = parsed_url.port
        except (TypeError, ValueError):
            raise RuntimeError(f"نشانی دانلود {asset_name} معتبر نیست.") from None
        if (
            parsed_url.scheme != "https"
            or parsed_url.hostname != "github.com"
            or parsed_url.path != expected_path
            or port not in {None, 443}
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise RuntimeError(f"مبدأ دانلود {asset_name} با انتشار رسمی GitHub مطابقت ندارد.")
        asset_size = item.get("size")
        if (
            isinstance(asset_size, bool)
            or not isinstance(asset_size, int)
            or not 1 <= asset_size <= 3_000_000_000
        ):
            raise RuntimeError(f"اندازهٔ دارایی {asset_name} در اطلاعات انتشار معتبر نیست.")
        selected[asset_name] = {
            "url": download_url,
            "sha256": digest.split(":", 1)[1].lower(),
            "size": asset_size,
        }
    return {"tag": tag, "assets": selected}


def _patch_linux_install_script(installer: Path) -> Path:
    """Replace upstream's unverified second-stage curl pipeline with the verified asset helper."""
    try:
        script = installer.read_text(encoding="utf-8")
    except OSError as exc:
        raise RuntimeError("نصب‌کنندهٔ Linux تأییدشده قابل خواندن نیست.") from exc

    start_marker = "download_and_extract() {"
    end_marker = "\n}\n\nfor BINDIR in"
    if script.count(start_marker) != 1:
        raise RuntimeError("ساختار تابع دانلود در نصب‌کنندهٔ رسمی Linux ناشناخته است؛ اجرا متوقف شد.")
    start = script.find(start_marker)
    end = script.find(end_marker, start)
    if end < 0:
        raise RuntimeError("مرز تابع دانلود در نصب‌کنندهٔ رسمی Linux پیدا نشد؛ اجرا متوقف شد.")

    replacement = """download_and_extract() {
    local url_base="$1"
    local dest_dir="$2"
    local filename="$3"
    local asset_name="${filename}.tar.zst"
    local archive_path="${OLLAMA_VERIFIED_ASSET_DIR}/${asset_name}"

    if ! available zstd; then
        error "Verified Ollama archives require zstd. Install zstd and retry."
    fi
    status "Downloading and verifying ${asset_name} from the pinned GitHub release"
    if ! "$OLLAMA_VERIFIED_PYTHON" "$OLLAMA_VERIFIED_RUNNER" --download-ollama-asset "$asset_name"; then
        error "The pinned Ollama release asset could not be verified; extraction was refused."
    fi
    if [ ! -s "$archive_path" ]; then
        error "The verified Ollama archive is missing or empty: ${asset_name}"
    fi
    local tar_path="${archive_path}.extract.tar"
    status "Decompressing SHA-256 verified ${asset_name}"
    rm -f "$tar_path"
    if ! zstd -d --force "$archive_path" -o "$tar_path"; then
        rm -f "$tar_path"
        error "Verified Ollama archive decompression failed."
    fi
    status "Extracting verified Ollama archive"
    if ! $SUDO tar -xf "$tar_path" -C "$dest_dir"; then
        rm -f "$tar_path"
        error "Verified Ollama archive extraction failed."
    fi
    rm -f "$tar_path"
}"""
    patched = script[:start] + replacement + script[end + 2:]
    output = installer.with_name("ollama-install-verified.sh")
    output.unlink(missing_ok=True)
    output.write_text(patched, encoding="utf-8", newline="\n")
    output.chmod(0o700)
    return output


def _ollama_asset_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _GitHubAssetRedirectHandler(),
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run(
    command: list[str],
    *,
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    # PYTHONHOME overrides virtual-environment prefix discovery in child
    # interpreters. It is not an application setting and must not escape into
    # subprocesses launched by this project (including its own .venv Python).
    child_env = dict(os.environ if env is None else env)
    child_env.pop("PYTHONHOME", None)
    try:
        return subprocess.run(command, cwd=cwd, text=True, check=False, env=child_env)
    except KeyboardInterrupt:
        # Ctrl+C is expected when stopping the local server; avoid noisy tracebacks.
        return subprocess.CompletedProcess(command, 130)


def _python_in_venv() -> Path:
    if os.name == "nt":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def _inside_venv() -> bool:
    return sys.prefix != sys.base_prefix


def _inside_project_venv() -> bool:
    """Return True only when this process uses the configured project runtime environment."""
    if not _inside_venv():
        return False
    try:
        return Path(sys.prefix).resolve() == VENV_DIR
    except OSError:
        return os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(
            os.path.abspath(VENV_DIR)
        )


def _requirements(dev: bool) -> list[str]:
    import tomllib

    with (ROOT / "pyproject.toml").open("rb") as file:
        project = tomllib.load(file)["project"]
    requirements = list(project.get("dependencies", []))
    if dev:
        requirements.extend(project.get("optional-dependencies", {}).get("dev", []))
    return requirements


def _requirement_name(requirement: str) -> str:
    name = re.split(r"[<>=!~;\[]", requirement, maxsplit=1)[0].strip()
    return re.sub(r"[-_.]+", "-", name).lower()


def _installed(requirement: str) -> bool:
    try:
        distribution = importlib.metadata.distribution(_requirement_name(requirement))
    except importlib.metadata.PackageNotFoundError:
        return False
    return bool(distribution.version)


def _cached_package_pins() -> dict[str, str]:
    """Return exact versions found in cached wheel/sdist filenames."""
    pins: dict[str, str] = {}
    if not WHEELHOUSE.exists():
        return pins
    for path in WHEELHOUSE.iterdir():
        name = path.name
        if path.suffix == ".whl":
            parts = name.split("-")
            if len(parts) >= 5:
                package, version = parts[0], parts[1]
            else:
                continue
        else:
            match = re.match(r"^(.+?)-([0-9][^-]*)\.(?:tar\.gz|zip)$", name)
            if not match:
                continue
            package, version = match.group(1), match.group(2)
        normalized = re.sub(r"[-_.]+", "-", package).lower()
        if normalized and version:
            pins[normalized] = version
    return pins


def _requirements_fingerprint(requirements: list[str], dev: bool) -> str:
    payload = {
        "requirements": sorted(requirements),
        "tooling": ["setuptools>=68", "wheel"],
        "dev": dev,
        "python": f"{sys.version_info.major}.{sys.version_info.minor}",
        "platform": sys.platform,
        "machine": platform.machine().lower(),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _cache_is_complete(fingerprint: str) -> bool:
    try:
        manifest = json.loads(CACHE_MANIFEST.read_text(encoding="utf-8"))
        if manifest.get("fingerprint") != fingerprint:
            return False
        files = manifest.get("files")
        return bool(files) and all((WHEELHOUSE / item).is_file() for item in files)
    except (OSError, ValueError, TypeError):
        return False


def _write_cache_manifest(fingerprint: str) -> None:
    files = sorted(
        path.name for path in WHEELHOUSE.iterdir()
        if path.is_file() and path.name != CACHE_MANIFEST.name
    )
    payload = {
        "fingerprint": fingerprint,
        "python": platform.python_version(),
        "platform": sys.platform,
        "machine": platform.machine(),
        "files": files,
    }
    CACHE_MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _probe_local_wheelhouse(requirements: list[str]) -> subprocess.CompletedProcess[str]:
    """Resolve the full dependency graph using only artifacts already cached locally."""
    with tempfile.TemporaryDirectory(prefix="prerequisites-probe-") as temporary:
        return subprocess.run(
            [
                sys.executable, "-m", "pip", "download", "--no-index",
                "--find-links", str(WHEELHOUSE), "--dest", temporary, *requirements,
            ],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )


def _ensure_wheelhouse(requirements: list[str], fingerprint: str) -> None:
    if _cache_is_complete(fingerprint):
        return

    # When no package artifacts exist yet, one resolver pass is the fastest way
    # to cache every direct and transitive dependency, even if already installed.
    if not _cached_package_pins():
        print("ساخت مخزن محلی پیش‌نیازها؛ دریافت بسته‌ها در prerequisites/wheels ...", flush=True)
        download = _run([
            sys.executable, "-m", "pip", "download",
            "--dest", str(WHEELHOUSE), *requirements,
        ])
        if download.returncode != 0:
            raise RuntimeError(
                "دریافت پیش‌نیازها ناموفق بود. اتصال اینترنت و دسترسی pip به مخزن بسته‌ها را بررسی کنید."
            )
        _write_cache_manifest(fingerprint)
        return

    # For a partial cache, first ask pip to resolve entirely offline. If an
    # artifact is missing, fetch only that missing distribution (without its
    # dependencies), then retry. Existing cached files are never fetched again.
    for _attempt in range(200):
        probe = _probe_local_wheelhouse(requirements)
        if probe.returncode == 0:
            _write_cache_manifest(fingerprint)
            return

        output = (probe.stdout or "") + "\n" + (probe.stderr or "")
        missing = re.search(r"No matching distribution found for ([^\r\n]+)", output)
        if not missing:
            raise RuntimeError(
                "بررسی آفلاین مخزن پیش‌نیازها شکست خورد و بسته مفقود قابل تشخیص نبود. "
                "جزئیات خطا: " + output[-1200:]
            )
        requirement = missing.group(1).strip().rstrip(".")
        print(f"بسته مفقود از مخزن محلی دریافت می‌شود: {requirement}", flush=True)
        download = _run([
            sys.executable, "-m", "pip", "download", "--no-deps",
            "--dest", str(WHEELHOUSE), "--find-links", str(WHEELHOUSE), requirement,
        ])
        if download.returncode != 0:
            raise RuntimeError(
                f"دریافت بسته مفقود «{requirement}» ناموفق بود؛ اجرای برنامه متوقف شد."
            )

    raise RuntimeError("تعداد تلاش‌های تکمیل مخزن پیش‌نیازها از حد مجاز گذشت.")


def _ensure_dependencies(dev: bool) -> None:
    PREREQUISITES.mkdir(parents=True, exist_ok=True)
    WHEELHOUSE.mkdir(parents=True, exist_ok=True)
    requirements = _requirements(dev) + ["setuptools>=68", "wheel"]
    fingerprint = _requirements_fingerprint(requirements, dev)

    # Keep an offline-reusable copy of every required package, regardless of
    # whether the current virtual environment already has it installed.
    _ensure_wheelhouse(requirements, fingerprint)

    print("بررسی و نصب وابستگی‌ها از مخزن محلی prerequisites/wheels ...", flush=True)
    install = _run([
        sys.executable, "-m", "pip", "install", "--no-index",
        "--find-links", str(WHEELHOUSE), *requirements,
    ])
    if install.returncode != 0:
        raise RuntimeError("نصب پیش‌نیازها از مخزن محلی ناموفق بود.")
    check = _run([sys.executable, "-m", "pip", "check"])
    if check.returncode != 0:
        raise RuntimeError("بررسی سازگاری وابستگی‌های نصب‌شده ناموفق بود.")
    project = _run([
        sys.executable, "-m", "pip", "install", "--no-index",
        "--find-links", str(WHEELHOUSE), "--no-build-isolation", "--no-deps", "-e", ".",
    ])
    if project.returncode != 0:
        raise RuntimeError("نصب خود پروژه ناموفق بود.")

def _download_once(
    url: str,
    destination: Path,
    *,
    expected_sha256: str | None = None,
    expected_size: int | None = None,
    opener: urllib.request.OpenerDirector | None = None,
) -> Path:
    if expected_sha256 is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", expected_sha256):
        raise ValueError("expected_sha256 must be a 64-character hexadecimal digest.")
    expected_sha256 = expected_sha256.lower() if expected_sha256 else None
    if expected_size is not None and (
        isinstance(expected_size, bool)
        or not isinstance(expected_size, int)
        or not 1 <= expected_size <= 3_000_000_000
    ):
        raise ValueError("expected_size must be an integer from 1 to 3 GB.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    manifest_path = destination.with_name(destination.name + ".download.json")
    part_path = destination.with_name(destination.name + ".part")
    part_manifest_path = destination.with_name(destination.name + ".part.json")

    if destination.is_file() and destination.stat().st_size > 0:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            metadata_matches = (
                int(manifest["size"]) == destination.stat().st_size
                and manifest.get("url") == url
                and (expected_size is None or destination.stat().st_size == expected_size)
            )
            digest_matches = (
                expected_sha256 is None
                or _sha256_file(destination) == expected_sha256
            )
            if metadata_matches and digest_matches:
                manifest_changed = False
                if expected_sha256 is not None and manifest.get("sha256") != expected_sha256:
                    manifest["sha256"] = expected_sha256
                    manifest_changed = True
                if expected_size is not None and manifest.get("expected_size") != expected_size:
                    manifest["expected_size"] = expected_size
                    manifest_changed = True
                if manifest_changed:
                    manifest_path.write_text(
                        json.dumps(manifest, ensure_ascii=False, indent=2),
                        encoding="utf-8",
                    )
                print(f"استفاده از فایل ذخیره‌شدهٔ تأییدشده: {destination}", flush=True)
                return destination
        except (OSError, ValueError, TypeError, KeyError):
            pass
        print("فایل ذخیره‌شده با نسخه/هش مورد انتظار تطبیق ندارد؛ دریافت مجدد آغاز می‌شود.", flush=True)

    # Keep partial bytes only when both the URL and expected release digest match.
    try:
        part_metadata = json.loads(part_manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        part_metadata = {}
    if part_path.exists() and (
        part_metadata.get("url") != url
        or part_metadata.get("sha256") != expected_sha256
        or part_metadata.get("expected_size") != expected_size
    ):
        part_path.unlink(missing_ok=True)
    part_manifest = {"url": url}
    if expected_sha256 is not None:
        part_manifest["sha256"] = expected_sha256
    if expected_size is not None:
        part_manifest["expected_size"] = expected_size
    part_manifest_path.write_text(
        json.dumps(part_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    offset = part_path.stat().st_size if part_path.is_file() else 0
    if expected_size is not None and offset >= expected_size:
        if (
            offset == expected_size
            and expected_sha256 is not None
            and _sha256_file(part_path) == expected_sha256
        ):
            part_path.replace(destination)
            part_manifest_path.unlink(missing_ok=True)
            manifest = {
                "size": expected_size,
                "url": url,
                "sha256": expected_sha256,
                "expected_size": expected_size,
            }
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"استفاده از فایل موقت کامل و تأییدشده: {destination}", flush=True)
            return destination
        part_path.unlink(missing_ok=True)
        offset = 0
        print(
            f"ادامه دانلود از فایل موقت: {offset / (1024 * 1024):.1f} MB دریافت شده است.",
            flush=True,
        )
    else:
        print(f"شروع دانلود: {url}", flush=True)

    request_headers = {"Range": f"bytes={offset}-"} if offset else {}
    request = urllib.request.Request(url, headers=request_headers)
    started = time.monotonic()
    session_downloaded = 0
    try:
        response = opener.open(request, timeout=30) if opener is not None else urllib.request.urlopen(request, timeout=30)
        with response:
            status = getattr(response, "status", response.getcode())
            content_range = response.headers.get("Content-Range", "")
            range_match = re.fullmatch(r"bytes\s+(\d+)-(\d+)/(\d+|\*)", content_range.strip())
            if status == 206:
                # A partial response is only safe to append when it matches the
                # exact Range request. Never treat an invalid 206 body as a full
                # download, or it could replace a valid partial file with a fragment.
                if (
                    not offset
                    or not range_match
                    or int(range_match.group(1)) != offset
                    or int(range_match.group(2)) < int(range_match.group(1))
                    or (
                        range_match.group(3) != "*"
                        and int(range_match.group(2)) >= int(range_match.group(3))
                    )
                ):
                    raise RuntimeError(f"سرور بازهٔ نامعتبر برای ادامهٔ دانلود برگرداند: {content_range!r}")
                mode = "ab"
                expected_range_length = int(range_match.group(2)) - int(range_match.group(1)) + 1
                total = int(range_match.group(3)) if range_match.group(3) != "*" else 0
                if expected_size is not None and total and total != expected_size:
                    raise RuntimeError("اندازهٔ Content-Range با اندازهٔ رسمی دارایی مطابقت ندارد.")
            else:
                # A server that ignores Range may return a complete 200 response;
                # restart from byte zero. Other 2xx responses are not valid here.
                if status != 200:
                    raise RuntimeError(f"کد HTTP غیرمنتظره برای دانلود: {status}")
                mode = "wb"
                expected_range_length = None
                offset = 0
                total_header = response.headers.get("Content-Length")
                total = int(total_header) if total_header and total_header.isdigit() else 0
                if expected_size is not None and total and total != expected_size:
                    raise RuntimeError("Content-Length با اندازهٔ رسمی دارایی مطابقت ندارد.")

            with part_path.open(mode) as temporary:
                while True:
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    if expected_size is not None and offset + session_downloaded + len(chunk) > expected_size:
                        raise RuntimeError("حجم دانلود از اندازهٔ رسمی دارایی بیشتر شد.")
                    temporary.write(chunk)
                    session_downloaded += len(chunk)
                    current_size = offset + session_downloaded
                    elapsed = max(time.monotonic() - started, 0.001)
                    speed_mb = session_downloaded / elapsed / (1024 * 1024)
                    done_mb = current_size / (1024 * 1024)
                    if total:
                        percent = min(100, current_size * 100 // total)
                        total_mb = total / (1024 * 1024)
                        bar_width = 24
                        filled = int(bar_width * percent / 100)
                        bar = "#" * filled + "-" * (bar_width - filled)
                        print(
                            f"\r[{bar}] {percent:3d}% | {done_mb:.1f}/{total_mb:.1f} MB | {speed_mb:.2f} MB/s",
                            end="", flush=True,
                        )
                    else:
                        print(
                            f"\rدریافت‌شده: {done_mb:.1f} MB | سرعت: {speed_mb:.2f} MB/s",
                            end="", flush=True,
                        )

        if expected_range_length is not None and session_downloaded != expected_range_length:
            raise RuntimeError(
                f"دانلود ناقص پاسخ بازه‌ای: {session_downloaded} بایت دریافت شد، "
                f"اما Content-Range انتظار {expected_range_length} بایت داشت. فایل موقت حفظ شد."
            )

        final_size = part_path.stat().st_size if part_path.exists() else 0
        if final_size == 0:
            raise RuntimeError(f"سرور فایل خالی برگرداند: {url}")
        if expected_size is not None and final_size != expected_size:
            raise RuntimeError("اندازهٔ نهایی فایل با اندازهٔ رسمی دارایی مطابقت ندارد؛ فایل موقت حفظ شد.")
        if total and final_size != total:
            raise RuntimeError(
                f"دانلود هنوز کامل نیست: {final_size / (1024 * 1024):.1f} از "
                f"{total / (1024 * 1024):.1f} MB دریافت شده است. فایل موقت حفظ شد؛ "
                "دوباره run.py را اجرا کنید تا دانلود از ادامه ادامه یابد."
            )

        if expected_sha256 is not None:
            actual_sha256 = _sha256_file(part_path)
            if actual_sha256 != expected_sha256:
                part_path.unlink(missing_ok=True)
                part_manifest_path.unlink(missing_ok=True)
                raise RuntimeError(
                    "هش SHA-256 فایل دانلودشده با digest رسمی GitHub مطابقت ندارد؛ "
                    "فایل اجرا/استخراج نشد و نسخهٔ قبلی دست‌نخورده باقی ماند."
                )

        part_path.replace(destination)
        part_manifest_path.unlink(missing_ok=True)
        manifest = {"size": final_size, "url": url}
        if expected_sha256 is not None:
            manifest["sha256"] = expected_sha256
        if expected_size is not None:
            manifest["expected_size"] = expected_size
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        elapsed = max(time.monotonic() - started, 0.001)
        print(
            f"\nدانلود کامل شد: {destination} ({final_size / (1024 * 1024):.1f} MB؛ "
            f"{elapsed:.1f} ثانیه در این نوبت)",
            flush=True,
        )
        return destination
    except Exception:
        # Intentionally keep .part and its URL metadata for the next run.
        raise

def _download_ollama_asset_cli(arguments: list[str]) -> int:
    """Download one Linux archive from the exact release manifest passed by the parent."""
    if len(arguments) != 1 or not _OLLAMA_LINUX_ASSET.fullmatch(arguments[0]):
        raise ValueError("A supported, exact Linux Ollama release asset name is required.")
    asset_name = arguments[0]
    raw_manifest = os.environ.get("OLLAMA_VERIFIED_RELEASE_ASSETS_JSON", "")
    try:
        release = json.loads(raw_manifest)
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("The pinned Ollama release manifest is unavailable or invalid.") from exc
    tag = release.get("tag") if isinstance(release, dict) else None
    assets = release.get("assets") if isinstance(release, dict) else None
    if not isinstance(tag, str) or not _OLLAMA_RELEASE_TAG.fullmatch(tag) or not isinstance(assets, dict):
        raise RuntimeError("The pinned Ollama release manifest has an invalid structure.")
    if os.environ.get("OLLAMA_VERSION") != tag.lstrip("v"):
        raise RuntimeError("OLLAMA_VERSION does not match the pinned Ollama release tag.")
    asset = assets.get(asset_name)
    if not isinstance(asset, dict):
        raise RuntimeError(f"The pinned Ollama release does not contain {asset_name}.")
    digest = asset.get("sha256")
    asset_size = asset.get("size")
    if (
        not isinstance(digest, str)
        or not re.fullmatch(r"[0-9a-fA-F]{64}", digest)
        or isinstance(asset_size, bool)
        or not isinstance(asset_size, int)
        or not 1 <= asset_size <= 3_000_000_000
    ):
        raise RuntimeError("The pinned Ollama asset is missing a valid SHA-256 digest or size.")
    url = asset.get("url")
    expected_path = f"/ollama/ollama/releases/download/{tag}/{asset_name}"
    try:
        parsed = urllib.parse.urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except (TypeError, ValueError):
        raise RuntimeError("The pinned Ollama asset URL is invalid.") from None
    if (
        parsed.scheme != "https"
        or hostname != "github.com"
        or parsed.path != expected_path
        or port not in {None, 443}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.netloc.endswith(":")
        or parsed.query
        or parsed.fragment
    ):
        raise RuntimeError("The pinned Ollama asset URL does not match the official GitHub release.")
    asset_dir = os.environ.get("OLLAMA_VERIFIED_ASSET_DIR", "").strip()
    if not asset_dir:
        raise RuntimeError("The verified Ollama asset cache directory is not configured.")
    destination = Path(asset_dir) / asset_name
    _download_once(
        url,
        destination,
        expected_sha256=asset.get("sha256"),
        expected_size=asset.get("size"),
        opener=_ollama_asset_opener(),
    )
    return 0


def _read_saved_setting(key: str, default: Any) -> Any:
    database = Path(os.environ.get("SETTINGS_DB_PATH", "data/settings.db"))
    if not database.is_absolute():
        database = ROOT / database
    if not database.is_file():
        return default
    try:
        connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
        try:
            row = connection.execute(
                "SELECT value_json FROM settings WHERE key=?", (key,)
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.OperationalError as exc:
        if "no such table: settings" in str(exc).lower():
            return default
        raise RuntimeError("The existing settings database could not be read safely; provider setup was stopped.") from exc
    except sqlite3.Error as exc:
        raise RuntimeError("The existing settings database could not be read safely; provider setup was stopped.") from exc
    if row is None:
        return default
    try:
        return json.loads(row[0])
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"The saved setting '{key}' is invalid; provider setup was stopped.") from exc


def _configured_llm_provider(purpose: str) -> str:
    raw = _read_saved_setting(f"{purpose}_llm_provider", "ollama")
    if not isinstance(raw, str) or raw not in {"ollama", "openai_compatible"}:
        raise RuntimeError(f"The configured {purpose} LLM provider is invalid.")
    return raw


def _configured_model_setting(key: str, env_name: str, default: str) -> str:
    raw = _read_saved_setting(key, None)
    if raw is None:
        raw = os.environ.get(env_name, default)
    if not isinstance(raw, str) or not raw.strip() or len(raw.strip()) > 200:
        raise RuntimeError(f"The saved model setting '{key}' is invalid.")
    return raw.strip()


def _configured_learning_model() -> str:
    """Resolve the model the app will actually use, without mutating saved settings."""
    def environment_default() -> str:
        override = os.environ.get("LEARNING_OLLAMA_MODEL")
        if override is None:
            return DEFAULT_LEARNING_MODEL
        model = override.strip()
        if not model or len(model) > 200:
            raise RuntimeError("LEARNING_OLLAMA_MODEL must be a non-empty model name of at most 200 characters.")
        return model

    database = Path(os.environ.get("SETTINGS_DB_PATH", "data/settings.db"))
    if not database.is_absolute():
        database = ROOT / database
    if not database.is_file():
        return environment_default()

    try:
        connection = sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
        try:
            row = connection.execute(
                "SELECT value_json FROM settings WHERE key='learning_ollama_model'"
            ).fetchone()
        finally:
            connection.close()
    except sqlite3.OperationalError as exc:
        if "no such table: settings" in str(exc).lower():
            return environment_default()
        raise RuntimeError("The existing settings database could not be read safely; Ollama setup was stopped.") from exc
    except sqlite3.Error as exc:
        raise RuntimeError("The existing settings database could not be read safely; Ollama setup was stopped.") from exc

    if row is None:
        return environment_default()
    try:
        configured = json.loads(row[0])
    except (TypeError, json.JSONDecodeError) as exc:
        raise RuntimeError("The saved learning model setting is invalid; Ollama setup was stopped.") from exc
    if not isinstance(configured, str) or not configured.strip() or len(configured.strip()) > 200:
        raise RuntimeError("The saved learning model setting is invalid; Ollama setup was stopped.")
    # The versioned DB migration changes this former built-in default to gpt-oss.
    if configured.strip() == "qwen3:8b":
        return DEFAULT_LEARNING_MODEL
    return configured.strip()


def _find_ollama() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    if os.name == "nt":
        candidates = [
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Ollama" / "ollama.exe",
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Ollama" / "ollama.exe",
        ]
    else:
        candidates = [Path.home() / ".local" / "bin" / "ollama", Path("/usr/local/bin/ollama"), Path("/usr/bin/ollama")]
    return str(next((item for item in candidates if item.is_file()), "")) or None


def _start_ollama_runtime(executable: str) -> subprocess.Popen[Any]:
    """Start the installed Ollama runtime in the current user context without creating a service."""
    system = platform.system()
    command = [executable, "serve"]
    if system == "Windows":
        desktop_app = Path(executable).resolve().with_name("ollama app.exe")
        if desktop_app.is_file():
            # The official Windows desktop app owns the background server and
            # supports hidden fast startup; standalone CLI installs use "serve".
            command = [str(desktop_app), "--hide", "--fast-startup"]

    child_env = dict(os.environ)
    child_env.pop("PYTHONHOME", None)
    process_options: dict[str, Any] = {
        "cwd": ROOT,
        "env": child_env,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if system == "Windows":
        process_options["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "DETACHED_PROCESS", 0)
        )
    else:
        process_options["start_new_session"] = True

    try:
        return subprocess.Popen(command, **process_options)
    except OSError as exc:
        raise RuntimeError(
            f"Could not start the installed Ollama runtime ({type(exc).__name__})."
        ) from exc


def _ollama_list(executable: str, *, timeout: float = 5.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [executable, "list"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout,
    )


def _ensure_ollama_server(
    executable: str,
    *,
    wait_seconds: float = 45.0,
    poll_interval: float = 1.0,
) -> subprocess.CompletedProcess[str]:
    """Use the existing server when ready; otherwise start it once and wait boundedly."""
    command = [executable, "list"]
    try:
        initial = _ollama_list(executable)
    except subprocess.TimeoutExpired:
        initial = subprocess.CompletedProcess(command, 124, "", "Ollama did not answer the initial readiness check.")
    if initial.returncode == 0:
        return initial

    print("Ollama نصب است اما API آن پاسخ نمی‌دهد؛ تلاش برای راه‌اندازی runtime موجود ...", flush=True)
    _start_ollama_runtime(executable)
    deadline = time.monotonic() + max(1.0, wait_seconds)
    last_error = (initial.stderr or "").strip()
    while time.monotonic() < deadline:
        try:
            result = _ollama_list(executable, timeout=min(5.0, max(1.0, deadline - time.monotonic())))
        except subprocess.TimeoutExpired:
            result = subprocess.CompletedProcess(command, 124, "", "Ollama readiness check timed out.")
        if result.returncode == 0:
            print("Ollama API پس از راه‌اندازی آماده شد.", flush=True)
            return result
        last_error = (result.stderr or "").strip() or (result.stdout or "").strip() or last_error
        time.sleep(min(max(0.0, poll_interval), max(0.0, deadline - time.monotonic())))

    detail = f" جزئیات: {last_error[:500]}" if last_error else ""
    raise RuntimeError(
        "Ollama نصب است و راه‌اندازی آن آغاز شد، اما API در مهلت ۴۵ ثانیه آماده نشد."
        + detail
    )


_INTERNAL_CODEX_CONTEXT_VARIANT = re.compile(r"-codex-(?:ctx(?:[0-9]+)?(?:-paa-[0-9]+-[0-9]+-[a-f0-9]{12})?|64k)$", re.IGNORECASE)


def _internal_codex_context_base_model(model: str) -> str | None:
    """Return the base tag for an app-generated Codex model variant, if any."""
    match = _INTERNAL_CODEX_CONTEXT_VARIANT.search(model.strip())
    if not match:
        return None
    return model.strip()[:match.start()]


def _ensure_ollama() -> list[str]:
    """Read-only, purpose-scoped Ollama preflight; never installs, starts, or pulls."""
    warnings: list[str] = []
    purposes = ("chat", "research_plan", "learning", "programming", "embedding", "factual_review")
    providers: dict[str, str] = {}
    for purpose in purposes:
        try:
            providers[purpose] = _configured_llm_provider(purpose)
        except RuntimeError as exc:
            warnings.append(f"{purpose}: provider configuration is invalid ({type(exc).__name__}).")

    ollama_purposes = [purpose for purpose, provider in providers.items() if provider == "ollama"]
    if not ollama_purposes:
        return warnings

    executable = _find_ollama()
    if not executable:
        warnings.append(
            "Ollama runtime: executable is unavailable; local inference capabilities remain unavailable. "
            "Startup performs no installation or download."
        )
        return warnings

    try:
        listed = _ollama_list(executable)
    except (OSError, subprocess.SubprocessError) as exc:
        warnings.append(
            f"Ollama runtime: local API could not be queried ({type(exc).__name__}); "
            "only Ollama-backed capabilities are unavailable."
        )
        return warnings
    if listed.returncode != 0:
        warnings.append(
            "Ollama runtime: local API is not ready; startup will not start or modify the service."
        )
        return warnings

    installed_models = {
        line.split()[0]
        for line in (listed.stdout or "").splitlines()
        if line.strip() and not line.lstrip().startswith("NAME ")
    }
    required_models: list[tuple[str, str]] = []

    def add_model(role: str, resolver) -> None:
        try:
            model = resolver()
        except (RuntimeError, ValueError) as exc:
            warnings.append(f"{role}: model configuration is invalid ({type(exc).__name__}).")
            return
        if isinstance(model, str) and model.strip():
            required_models.append((role, model.strip()))
        else:
            warnings.append(f"{role}: no model is configured for this capability.")

    if providers.get("chat") == "ollama":
        add_model("مدل گفتگو", lambda: _configured_model_setting(
            "chat_ollama_model",
            "CHAT_OLLAMA_MODEL",
            os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL,
        ))
    if providers.get("research_plan") == "ollama":
        add_model("مدل برنامه‌ریزی پژوهش", lambda: _configured_model_setting(
            "research_plan_ollama_model", "RESEARCH_PLAN_OLLAMA_MODEL", DEFAULT_MODEL
        ))
    if providers.get("learning") == "ollama":
        add_model("مدل یادگیری", _configured_learning_model)
    if providers.get("programming") == "ollama":
        add_model("مدل برنامه‌نویسی", lambda: _configured_model_setting(
            "programming_ollama_model", "PROGRAMMING_OLLAMA_MODEL", "qwen3:14b"
        ))
    if providers.get("embedding") == "ollama":
        add_model("مدل embedding", lambda: _configured_model_setting(
            "ollama_embedding_model", "OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"
        ))

    if providers.get("factual_review") == "ollama":
        configured_reviewer = _read_saved_setting(
            "factual_review_ollama_model",
            os.environ.get("FACTUAL_REVIEW_OLLAMA_MODEL", ""),
        )
        if configured_reviewer is None or (
            isinstance(configured_reviewer, str) and not configured_reviewer.strip()
        ):
            configured_reviewer = os.environ.get("FACTUAL_REVIEW_OLLAMA_MODEL", "")
        if configured_reviewer:
            if (
                not isinstance(configured_reviewer, str)
                or not configured_reviewer.strip()
                or len(configured_reviewer.strip()) > 200
            ):
                warnings.append("مدل بازبینی factual: تنظیم مدل نامعتبر است.")
            else:
                required_models.append(("مدل بازبینی factual", configured_reviewer.strip()))

    for role, model in required_models:
        if model in installed_models:
            continue
        base_model = _internal_codex_context_base_model(model)
        if base_model is not None:
            if (
                role == "مدل گفتگو"
                and base_model in installed_models
            ):
                print(
                    f"{role}: مقدار قدیمی به Codex context variant موقت اشاره می‌کند؛ "
                    f"تنظیمات هنگام راه‌اندازی به مدل پایهٔ نصب‌شده {base_model} برمی‌گردد. هیچ pullای اجرا نمی‌شود.",
                    flush=True,
                )
                continue
            base_state = (
                f"مدل پایهٔ {base_model} نصب است؛ آن را در تنظیمات انتخاب کنید."
                if base_model in installed_models
                else f"مدل پایهٔ {base_model} نیز نصب نیست؛ یک مدل پایهٔ نصب‌شده انتخاب کنید."
            )
            warnings.append(
                f"{role}: مقدار ذخیره‌شده {model} یک variant داخلی Codex است، نه مدل قابل دریافت از رجیستری؛ "
                f"تنظیم تغییر نکرد و pull اجرا نشد. {base_state}"
            )
        else:
            warnings.append(
                f"{role}: مدل انتخاب‌شده {model} نصب نیست؛ فقط همین قابلیت unavailable است. "
                "مدل از UI و با اقدام صریح نصب شود؛ startup هیچ pullای اجرا نمی‌کند."
            )
    return warnings


def _powershell_candidates() -> list[str]:
    """Discover installed PowerShell engines without pinning a major version."""
    from app.windows_powershell import windows_powershell_candidates

    return windows_powershell_candidates(
        system=platform.system(),
        which=shutil.which,
        environ=os.environ,
    )


def _find_compatible_powershell() -> tuple[str, str] | None:
    """Return an installed PowerShell host after probing its real capabilities."""
    from app.windows_powershell import find_compatible_powershell

    return find_compatible_powershell(
        _powershell_candidates(),
        run=subprocess.run,
        cwd=ROOT,
    )


def _ensure_state_broker() -> bool:
    """Initialize the current user's native state directory without a service or elevation."""
    from app.autonomous_engineering_native_transport import setup_native_state

    try:
        result = setup_native_state()
    except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
        print(
            f"فضای بومی ثبت وضعیت آماده نشد ({type(exc).__name__})؛ "
            "رابط محلی در حالت محدود اجرا می‌شود.",
            file=sys.stderr,
            flush=True,
        )
        return False
    if result.get("ready") is not True:
        print("فضای بومی ثبت وضعیت آماده نیست؛ قابلیت‌های وابسته غیرفعال می‌مانند.", file=sys.stderr, flush=True)
        return False
    print("فضای بومی ثبت وضعیت با هویت کاربر فعلی آماده است.", flush=True)
    return True


def main() -> int:
    if sys.version_info < MIN_PYTHON:
        print("این پروژه به Python 3.11 یا جدیدتر نیاز دارد. ابتدا Python را نصب/به‌روزرسانی کنید.")
        return 2
    managed_env = "--managed-env" in sys.argv[1:]
    inside_project_venv = _inside_project_venv()
    if managed_env and not inside_project_venv:
        print(
            "راه‌اندازی مدیریت‌شده خارج از محیط مجازی همین پروژه تشخیص داده شد؛ "
            "برای جلوگیری از اجرای تودرتو، شروع برنامه متوقف شد.",
            file=sys.stderr,
        )
        print(
            f"sys.executable={sys.executable}; sys.prefix={sys.prefix}; "
            f"expected_prefix={VENV_DIR}",
            file=sys.stderr,
        )
        return 2

    if not inside_project_venv:
        python = _python_in_venv()
        if not python.exists():
            print("ساخت محیط مجازی پروژه ...", flush=True)
            try:
                venv.EnvBuilder(with_pip=True).create(VENV_DIR)
            except Exception as exc:
                print(f"ساخت محیط مجازی ناموفق بود: {exc}")
                return 2
        return _run([str(python), str(Path(__file__).resolve()), "--managed-env", *sys.argv[1:]]).returncode

    dev = "--dev" in sys.argv[1:]
    check_only = "--check-only" in sys.argv[1:]
    try:
        _ensure_dependencies(dev)
    except (RuntimeError, OSError, urllib.error.URLError, subprocess.SubprocessError) as exc:
        print(f"وابستگی‌های ضروری برنامه آماده نیستند: {exc}", file=sys.stderr)
        return 2

    # Load optional user-scoped settings before the native runtime resolves its state root.
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env", override=False)
    # The supported local Engineering runtime always uses per-user native state.
    # A child Runner inherits this exact backend and state-root selection.
    os.environ["AUTONOMOUS_ENGINEERING_STATE_BACKEND"] = "native"

    unavailable_prerequisites: list[str] = []
    try:
        if not _ensure_state_broker():
            unavailable_prerequisites.append("State Broker")
    except (RuntimeError, OSError, urllib.error.URLError, subprocess.SubprocessError) as exc:
        unavailable_prerequisites.append("State Broker")
        print(f"فضای پیشرفت مشترک آماده نیست: {exc}", file=sys.stderr, flush=True)

    try:
        ollama_warnings = _ensure_ollama()
        unavailable_prerequisites.extend(ollama_warnings)
        for warning in ollama_warnings:
            print(warning, file=sys.stderr, flush=True)
    except (RuntimeError, OSError, urllib.error.URLError, subprocess.SubprocessError) as exc:
        unavailable_prerequisites.append("Ollama runtime")
        print(f"Ollama runtime آماده نیست: {type(exc).__name__}", file=sys.stderr, flush=True)

    if check_only:
        if unavailable_prerequisites:
            print(
                "پیش‌نیازهای آماده‌نشده: " + ", ".join(unavailable_prerequisites),
                file=sys.stderr,
                flush=True,
            )
            return 2
        print("بررسی و آماده‌سازی پیش‌نیازها کامل شد.")
        return 0

    if unavailable_prerequisites:
        print(
            "برنامه در حالت محدود اجرا می‌شود؛ رابط محلی در دسترس خواهد بود و وضعیت پیش‌نیازهای ناقص را نمایش می‌دهد: "
            + ", ".join(unavailable_prerequisites),
            file=sys.stderr,
            flush=True,
        )
    print("اجرای دستیار ...", flush=True)
    return _run([
        sys.executable, "-m", "uvicorn", "app.main:app",
        "--host", os.environ.get("HOST", "127.0.0.1"),
        "--port", os.environ.get("PORT", "8000"),
    ]).returncode


def _print_help() -> None:
    print(
        "Personal AI Assistant launcher\n"
        "\n"
        "Usage: python run.py [--dev] [--check-only] [--help]\n"
        "\n"
        "Options:\n"
        "  --dev          Install development dependencies before startup.\n"
        "  --check-only   Check prerequisites and exit without starting the web UI.\n"
        "  -h, --help     Show this help without installing or starting anything.\n"
    )


if __name__ == "__main__":
    if any(argument in {"-h", "--help"} for argument in sys.argv[1:]):
        _print_help()
        raise SystemExit(0)
    if sys.argv[1:2] == ["--download-ollama-asset"]:
        try:
            raise SystemExit(_download_ollama_asset_cli(sys.argv[2:]))
        except Exception as exc:
            print(f"Verified Ollama asset download failed: {exc}", file=sys.stderr)
            raise SystemExit(2)
    raise SystemExit(main())
