from __future__ import annotations

import pytest


def test_learning_host_adapter_configures_host_ports_and_keeps_candidates_module_local():
    from app import learning

    assert learning.__name__ == "app.modules.learning.application.learning_service"
    assert callable(learning.create_job)
    assert callable(learning.run_job)
    assert callable(learning.submit_assessment)

    expected = {
        "ollama": "app.ollama",
        "web_sources": "app.web_sources",
        "learning_prerequisites": "app.learning_prerequisites",
        "factual_knowledge": "app.factual_knowledge",
        "knowledge_repository": "app.modules.knowledge.repository",
        "hardware": "app.hardware",
        "knowledge_base": "app.knowledge_base",
        "experience": "app.experience",
        "claim_review": "app.claim_review",
        "learning_durable_budget": "app.learning_durable_budget",
        "learning_tasks": "app.learning_tasks",
        "learning_candidates": "app.modules.learning.application.candidates",
    }
    assert learning.learning_candidates.__name__ == "app.modules.learning.application.candidates"
    for name, module_name in expected.items():
        port = learning.get_port(name)
        assert port._module_name == module_name


    from app.modules.learning.application.ports import LearningPortUnavailable

    with pytest.raises(LearningPortUnavailable, match="db"):
        learning.get_port("db")
