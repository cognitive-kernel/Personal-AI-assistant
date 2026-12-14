"""Host adapter for Learning assessment review configuration."""
from __future__ import annotations

import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app.modules.learning.api import configure_assessment_review

_implementation = configure_assessment_review(
    settings_provider=_host_db.get_settings,
    ollama_provider=_host_ollama,
)

sys.modules[__name__] = _implementation
