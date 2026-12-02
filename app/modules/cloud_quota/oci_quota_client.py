"""Compatibility module alias for the oci_quota_client provider adapter."""
from importlib import import_module as _import_module
import sys as _sys

_target = _import_module(f"{__package__}.adapters.oci_quota_client")
_sys.modules[__name__] = _target
