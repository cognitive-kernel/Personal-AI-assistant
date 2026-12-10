"""Host compatibility adapter for the portable Storage backup engine."""
import os
import sys
from pathlib import Path

from ...config import defaults
from ...modules.storage import backup as _implementation

_implementation.configure_database_paths(
    lambda: {
        "settings": defaults.settings_db_path,
        "learning": os.getenv("LEARNING_MODULE_DB_PATH") or defaults.learning_db_path,
        "cloud_resources": os.getenv("CLOUD_RESOURCES_DB_PATH") or defaults.cloud_resources_db_path,
        "task_runtime": os.getenv("TASK_RUNTIME_DB_PATH") or str(Path.home() / ".task-runtime" / "task_runtime.sqlite3"),
    }
)

sys.modules[__name__] = _implementation
