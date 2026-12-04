"""Compatibility facade for Host Knowledge claim-review composition."""
from importlib import import_module
import sys

sys.modules[__name__] = import_module("app.host.adapters.knowledge.claim_review")
