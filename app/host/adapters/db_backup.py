"""Host compatibility adapter for the portable Storage backup engine."""
import sys

from ...config import defaults
from ...modules.cloud_resources.infrastructure.database import (
    database_path as cloud_resources_database_path,
)
from ...modules.learning.infrastructure.database import (
    database_path as learning_database_path,
)
from ...modules.storage import backup as _implementation
from ...modules.task_runtime.infrastructure.database import (
    database_path as task_runtime_database_path,
)

_implementation.configure_database_paths(
    lambda: {
        "settings": defaults.settings_db_path,
        "learning": str(learning_database_path()),
        "cloud_resources": str(cloud_resources_database_path()),
        "task_runtime": str(task_runtime_database_path()),
    }
)

sys.modules[__name__] = _implementation
