from __future__ import annotations


def test_learning_host_adapter_configures_module_service_and_all_ports():
    from app import learning

    assert learning.__name__ == "app.modules.learning.application.learning_service"
    assert callable(learning.create_job)
    assert callable(learning.run_job)
    assert callable(learning.submit_assessment)

    expected = {
        "db": "app.db",
        "ollama": "app.ollama",
        "web_sources": "app.web_sources",
        "learning_prerequisites": "app.learning_prerequisites",
        "factual_knowledge": "app.factual_knowledge",
        "knowledge_repository": "app.modules.knowledge.repository",
        "hardware": "app.hardware",
        "knowledge_base": "app.knowledge_base",
        "experience": "app.experience",
        "learning_candidates": "app.learning_candidates",
        "claim_review": "app.claim_review",
        "learning_pipeline_budget": "app.learning_pipeline_budget",
        "learning_durable_budget": "app.learning_durable_budget",
        "learning_tasks": "app.learning_tasks",
    }
    for name, module_name in expected.items():
        port = learning.get_port(name)
        assert port._module_name == module_name
