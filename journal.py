"""Record files before setup changes them, and put them back.

Standard library only, so an interrupted setup can be undone by any Python,
even when the runtime that started it is gone.
"""

import base64
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    tmp.chmod(mode)
    tmp.replace(path)


def snapshot(path):
    if path.is_symlink():
        return {"kind": "link", "target": os.readlink(path)}
    if path.exists():
        return {
            "kind": "file",
            "data": base64.b64encode(path.read_bytes()).decode(),
            "mode": stat.S_IMODE(path.stat().st_mode),
        }
    return {"kind": "none"}


def put_back(path, old):
    if path.is_symlink() or path.exists():
        path.unlink()
    if old["kind"] == "link":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(old["target"])
    elif old["kind"] == "file":
        write(path, base64.b64decode(old["data"]), old["mode"])


class Journal:
    """Remember each path before it changes so a failed setup restores all of them.

    With a file, the record is on disk before the first change, so the next
    setup can undo an interrupted one.
    """

    def __init__(self, file=None):
        self.file = file
        self.saved = {}

    def prepare(self, paths):
        for path in paths:
            self.saved.setdefault(Path(path), snapshot(Path(path)))
        if self.file:
            rows = {str(k): v for k, v in self.saved.items()}
            write(self.file, json.dumps(rows).encode(), 0o600)

    def keep(self, path):
        if path not in self.saved:
            if self.file:
                raise RuntimeError(f"{path} was not recorded before setup began")
            self.saved[path] = snapshot(path)

    def write(self, path, data, mode=0o644):
        self.keep(path)
        write(path, data, mode)

    def unlink(self, path):
        self.keep(path)
        path.unlink(missing_ok=True)

    def symlink(self, path, target):
        self.keep(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)

    def undo(self):
        for path, old in reversed(list(self.saved.items())):
            put_back(path, old)


def restore(file):
    rows = json.loads(Path(file).read_text())
    for name, old in reversed(list(rows.items())):
        put_back(Path(name), old)


if __name__ == "__main__":
    restore(sys.argv[1])
