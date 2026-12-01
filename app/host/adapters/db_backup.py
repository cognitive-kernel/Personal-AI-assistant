"""Host compatibility adapter for the portable Storage backup engine."""
import sys

from ...config import defaults
from ...modules.storage import backup as _implementation

_implementation.configure_database_paths(
    lambda: {
        "settings": defaults.settings_db_path,
        "learning": defaults.learning_db_path,
        "cloud_resources": defaults.cloud_resources_db_path,
    }
)

sys.modules[__name__] = _implementation
