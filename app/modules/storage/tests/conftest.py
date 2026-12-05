from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT.parent))
