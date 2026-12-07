from importlib import import_module

import pytest


def test_host_learning_service_is_only_a_public_module_alias():
    from app.modules.learning.api.ports import (
        LearningPortUnavailable,
        clear_ports,
        get_port,
    )

    clear_ports()
    try:
        host_service = import_module("app.host.adapters.learning.service")
        public_service = import_module("app.modules.learning.api.learning_service")
        assert host_service is public_service
        capabilities = import_module("app.host.adapters.learning.capabilities")
        public_capabilities = import_module("app.modules.learning.api.capabilities")
        assert capabilities.get_capability_map is public_capabilities.get_capability_map
        lifecycle = import_module("app.host.adapters.knowledge.lifecycle")
        public_lifecycle = import_module("app.modules.learning.api.candidate_lifecycle")
        assert lifecycle is public_lifecycle
        candidate_routes = import_module("app.host.adapters.learning.candidate_routes")
        public_candidate_routes = import_module("app.modules.learning.api.candidate_routes")
        assert candidate_routes is public_candidate_routes
        chat_candidates = import_module("app.host.adapters.learning.chat_candidates")
        public_chat_candidates = import_module("app.modules.learning.api.candidates")
        assert chat_candidates is public_chat_candidates
        assert callable(host_service.learning_connection)
        assert isinstance(host_service.get_settings(), dict)
        with pytest.raises(LearningPortUnavailable):
            get_port("ollama")
        with pytest.raises(LearningPortUnavailable):
            get_port("hardware")
    finally:
        clear_ports()
