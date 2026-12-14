"""Public package entrypoint for Learning claim-to-test coverage contracts."""
import sys as _sys
from ..domain import claim_test_coverage as _implementation

_sys.modules[__name__] = _implementation
