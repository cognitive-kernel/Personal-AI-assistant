"""Command-line diagnostics for the standalone platform-adapters package."""
from __future__ import annotations

import json
import platform
from typing import Sequence

from .adapters.hardware import detect_hardware
from .adapters.windows_powershell import find_compatible_powershell, windows_powershell_candidates


def build_diagnostics() -> dict:
    """Collect portable hardware telemetry and optional Windows PowerShell status."""
    system = platform.system()
    powershell = {
        "supported": system == "Windows",
        "compatible": False,
        "path": None,
        "version": None,
    }
    if system == "Windows":
        compatible = find_compatible_powershell(windows_powershell_candidates())
        if compatible is not None:
            powershell.update({
                "compatible": True,
                "path": compatible[0],
                "version": compatible[1],
            })
    return {
        "contract": "platform-adapters.diagnostics.v1",
        "platform": {"system": system, "release": platform.release(), "machine": platform.machine()},
        "hardware": detect_hardware(),
        "powershell": powershell,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Print a JSON diagnostics document and return a process exit code."""
    import argparse

    parser = argparse.ArgumentParser(description="Print platform and hardware capability diagnostics.")
    parser.parse_args(argv)
    print(json.dumps(build_diagnostics(), ensure_ascii=False, sort_keys=True))
    return 0
