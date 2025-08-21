import sys
from pathlib import Path

# Add project ROOT so "src" is importable as a top-level package
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
