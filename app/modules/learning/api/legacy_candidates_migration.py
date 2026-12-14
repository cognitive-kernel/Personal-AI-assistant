"""Public package entrypoint for the verified legacy candidate data migration."""
import sys as _sys
from ..infrastructure import legacy_candidates_migration as _implementation

_sys.modules[__name__] = _implementation
