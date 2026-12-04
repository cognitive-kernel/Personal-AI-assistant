from learning_module.application.ports import clear_ports
from learning_module.application.capabilities import get_capability_map


def test_capability_map_degrades_when_database_port_is_disabled():
    clear_ports()
    result = get_capability_map()
    assert result["count"] == 0
    assert result["capabilities"] == []
    assert result["summary"]["not_assessed"] == 0
