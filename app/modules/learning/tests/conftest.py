from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
MODULES_ROOT = MODULE_ROOT.parent
for path in (MODULE_ROOT, MODULES_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
