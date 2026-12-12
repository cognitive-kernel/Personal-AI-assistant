"""Host compatibility adapter for the portable Storage backup engine."""
import sys

from ...modules.storage import backup as _implementation
from ...modules.learning.api import get_storage_contract as learning_storage_contract
from ...modules.cloud_resources.api import get_storage_contract as cloud_resources_storage_contract
from ...modules.task_runtime.api import get_storage_contract as task_runtime_storage_contract
from ...config import defaults

_implementation.configure_database_paths(
    lambda: {
        "settings": defaults.settings_db_path,
        "learning": learning_storage_contract()["database_path"],
        "cloud_resources": cloud_resources_storage_contract()["database_path"],
        "task_runtime": task_runtime_storage_contract()["database_path"],
    }
)

sys.modules[__name__] = _implementation
