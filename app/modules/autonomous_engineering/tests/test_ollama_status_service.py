from __future__ import annotations

import ast
from pathlib import Path

import pytest

from engineering_module.adapters.ollama_metadata import (
    OllamaModelMetadataError,
    resolve_model_architecture,
)
from engineering_module.application import ollama_status


def test_status_service_imports_without_host_or_optional_fastapi_dependency():
    assert callable(ollama_status.ollama_status)
    assert ollama_status.NoRedirectHandler is not None
    assert hasattr(ollama_status.HTTPException, "__init__")


def test_status_service_has_no_host_or_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "application" / "ollama_status.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)


def test_local_ollama_metadata_adapter_resolves_only_declared_architectures():
    info = {
        "general.architecture": "llama",
        "llama.context_length": 131072,
    }
    assert resolve_model_architecture(info, None) == "llama"
    with pytest.raises(OllamaModelMetadataError):
        resolve_model_architecture({"general.architecture": "unknown"}, None)
