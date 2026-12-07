from importlib import import_module

import pytest


def test_host_learning_service_is_only_a_public_module_alias():
    from app.modules.learning.application.ports import (
        LearningPortUnavailable,
        clear_ports,
        get_port,
    )

    clear_ports()
    try:
        host_service = import_module("app.host.adapters.learning.service")
        public_service = import_module("app.modules.learning.api.learning_service")
        assert host_service is public_service
        assert callable(host_service.learning_connection)
        assert isinstance(host_service.get_settings(), dict)
        with pytest.raises(LearningPortUnavailable):
            get_port("ollama")
        with pytest.raises(LearningPortUnavailable):
            get_port("hardware")
    finally:
        clear_ports()
