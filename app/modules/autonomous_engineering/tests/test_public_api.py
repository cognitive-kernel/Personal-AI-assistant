from app.modules.autonomous_engineering import (
    BrokerSetupError,
    PreflightError,
    has_open_autonomous_pr,
    run_history,
    setup_state_broker,
)


def test_autonomous_engineering_host_contracts_are_public():
    assert issubclass(BrokerSetupError, Exception)
    assert issubclass(PreflightError, Exception)
    assert callable(has_open_autonomous_pr)
    assert callable(setup_state_broker)
    assert callable(run_history.workflow_runs)
