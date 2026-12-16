"""Start the overlay from an Omarchy checkout or an existing desktop install."""

import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
runtime = Path(sys.argv[1])
if not (root / "launch.py").is_file():
    root = runtime
app = root / "launch.py"
python = runtime / ".venv/bin/python"
if (runtime / ".toolbox").is_file() and python.is_file() and os.access(python, os.X_OK):
    os.environ.pop("TOOLBOX_EDITION", None)
    os.execv(python, [str(python), "-I", "-B", str(app), "flow"])

sys.path.insert(0, str(root))
from kit import portable  # noqa: E402

python = portable.cached()
if python:
    os.environ["TOOLBOX_EDITION"] = "wheels"
    os.execv(python, [str(python), "-I", "-B", str(app), "flow"])
os.environ["TOOLBOX_EDITION"] = "core"
os.execv(sys.executable, [sys.executable, "-I", "-B", "-S", str(app), "flow"])
