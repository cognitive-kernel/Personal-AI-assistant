from learning_module.application import ports
from learning_module.application.capabilities import get_capability_map


def test_capability_map_degrades_when_database_port_is_disabled(monkeypatch):
    monkeypatch.setattr(ports, "_PORTS", {})
    result = get_capability_map()
    assert result["count"] == 0
    assert result["capabilities"] == []
    assert result["summary"]["not_assessed"] == 0
