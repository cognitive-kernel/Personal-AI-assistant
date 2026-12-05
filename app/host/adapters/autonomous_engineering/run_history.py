"""Host adapter translating portable Autonomous Engineering history errors to HTTP."""
from fastapi import HTTPException

from app.modules.autonomous_engineering import run_history as _implementation
from app.modules.autonomous_engineering.run_history import RunHistoryError


def __getattr__(name):
    return getattr(_implementation, name)


def workflow_runs(*args, **kwargs):
    try:
        return _implementation.workflow_runs(*args, **kwargs)
    except RunHistoryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def verified_workflow_run(*args, **kwargs):
    try:
        return _implementation.verified_workflow_run(*args, **kwargs)
    except RunHistoryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
