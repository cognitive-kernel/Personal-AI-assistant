from learning_module.application import capabilities
from learning_module.infrastructure.database import ModuleDatabaseError


def test_capability_map_degrades_when_private_database_is_unavailable(monkeypatch):
    def unavailable():
        raise ModuleDatabaseError("private store unavailable")

    monkeypatch.setattr(capabilities, "_initialize_learning_store", unavailable)
    result = capabilities.get_capability_map()
    assert result["count"] == 0
    assert result["capabilities"] == []
    assert result["summary"]["not_assessed"] == 0
