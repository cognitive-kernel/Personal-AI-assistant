from pathlib import Path
import sys

MODULES_ROOT = Path(__file__).resolve().parents[2]
if str(MODULES_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULES_ROOT))
