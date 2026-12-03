"""Host adapter translating portable Autonomous Engineering preflight errors to HTTP."""
from fastapi import HTTPException

from app.modules.autonomous_engineering.pr_preflight import (
    PreflightError,
    has_open_autonomous_pr as _has_open_autonomous_pr,
)


def has_open_autonomous_pr(gh: str, *, repository: str, run_command):
    try:
        return _has_open_autonomous_pr(
            gh, repository=repository, run_command=run_command
        )
    except PreflightError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
