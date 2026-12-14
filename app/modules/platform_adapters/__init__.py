"""Portable OS and hardware capability adapters."""
from .adapters import hardware as hardware
from .adapters.hardware import detect_gpu, detect_hardware, dynamic_ram_budget_gb, ensure_resource_headroom, model_keep_alive, runtime_limits
from .adapters.windows_powershell import find_compatible_powershell, windows_powershell_candidates

__all__ = ["hardware", "detect_gpu", "detect_hardware", "dynamic_ram_budget_gb", "ensure_resource_headroom", "model_keep_alive", "runtime_limits", "find_compatible_powershell", "windows_powershell_candidates"]
