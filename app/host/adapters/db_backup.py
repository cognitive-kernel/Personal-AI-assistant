"""Host compatibility adapter for the portable Storage backup engine."""
import sys

from ...config import defaults
from ...modules.cloud_resources.infrastructure import database as cloud_resources_database
from ...modules.task_runtime.infrastructure import database as task_runtime_database
from ...modules.storage import backup as _implementation

_implementation.configure_database_paths(
    lambda: {
        "settings": defaults.settings_db_path,
        "learning": defaults.learning_db_path,
        # Resolve the same module-owned paths used by live connections. Host
        # defaults can change during tests or per deployment after import.
        "cloud_resources": str(cloud_resources_database.database_path()),
        "task_runtime": str(task_runtime_database.database_path()),
    }
)

sys.modules[__name__] = _implementation
