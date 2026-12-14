from pathlib import Path

from app.modules.learning.application import candidate_lifecycle
from app.modules.learning.domain.candidate_review_policy import registrable_source_domain


def test_candidate_lifecycle_module_imports_without_host_ports():
    candidate_lifecycle.reset_ports()
    assert registrable_source_domain("docs.python.org") == "python.org"


def test_candidate_lifecycle_owns_optional_reviewer_client_and_degrades_without_endpoint(monkeypatch):
    monkeypatch.delenv("LEARNING_API_BASE_URL", raising=False)
    client = candidate_lifecycle.learning_review_client
    assert client.__name__ == "app.modules.learning.infrastructure.review_client"
    assert client.list_reviewers() == []
    assert client._TIMEOUT_SECONDS == 15.0


def test_candidate_lifecycle_module_has_no_host_or_sibling_module_imports():
    import ast

    source = Path(__file__).parents[1] / "application" / "candidate_lifecycle.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    assert not [name for name in imported if name == "app" or name.startswith("app.")]
