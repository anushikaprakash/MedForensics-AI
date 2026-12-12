import os
from pathlib import Path

_temproot = Path(__file__).resolve().parent / ".pytest_temp"
_temproot.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", str(_temproot))
