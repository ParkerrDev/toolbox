import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kit import ROOT, portable


class StandardInstall(unittest.TestCase):
    def test_offline_examples(self):
        code = """
import sys, tempfile
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import kit
from kit import portable
kit.load()
seen = 0
for key, action in kit.ACTIONS.items():
    if portable.offline(key, action):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(sys.argv[1]) / "manifest.json"] if key == "file-hash" else []
            kit.dispatch(key, action.example, paths, {}, tmp)
            seen += 1
assert seen >= 200
"""
        subprocess.run(
            [sys.executable, "-IBS", "-c", code, ROOT], check=True, timeout=45
        )

    def test_no_desktop_integration(self):
        with tempfile.TemporaryDirectory() as home:
            events = [
                {"key": "json-formatter"},
                {"id": "submit", "value": '{"ok":true}'},
                {"key": "image-resize"},
            ]
            result = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    ROOT / "plugin/flow.py",
                    Path(home) / "missing",
                ],
                env={"HOME": home, "PATH": os.defpath},
                input="".join(json.dumps(e) + "\n" for e in events),
                capture_output=True,
                text=True,
                check=True,
                timeout=15,
            )
            form, output, prompt = map(json.loads, result.stdout.splitlines())
            self.assertEqual(form["mode"], "text")
            self.assertEqual(json.loads(output["body"]), {"ok": True})
            self.assertEqual(prompt["rows"][0]["name"], "Download and continue")
            self.assertFalse((Path(home) / ".cache").exists())


class PrivateCache(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_CACHE_HOME=str(self.home)))

    def test_no_cached_executable_on_startup(self):
        folder = portable.location()
        for target in (folder, folder.with_name(folder.name.removeprefix("wheels-"))):
            binary = target / "bin/python"
            binary.parent.mkdir(parents=True)
            binary.write_text("#!/bin/sh\nexit 49\n")
            binary.chmod(0o755)
            (target / ".ready").touch()
        proc = subprocess.run(
            [sys.executable, "-IBS", ROOT / "plugin/flow.py", self.home / "missing"],
            env={
                "HOME": str(self.home),
                "XDG_CACHE_HOME": str(self.home),
                "PATH": os.defpath,
            },
            input='{"key":"json-formatter"}\n',
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
        self.assertEqual(json.loads(proc.stdout)["mode"], "text")

    def test_reject_relative_and_parent_traversal(self):
        for path in ["relative", str(self.home / "../shared")]:
            with self.subTest(path=path), patch.dict(os.environ, XDG_CACHE_HOME=path):
                self.assertIsNone(portable.cached())
                with self.assertRaises(ValueError):
                    portable.download()

    def test_unsafe_ancestors_and_links(self):
        # Simulate system owners and modes without depending on the CI mount.
        folder = portable.location()
        packages = folder / "packages"
        record = os.stat_result(
            (stat.S_IFDIR | 0o700, 0, 0, 1, os.getuid(), 0, 0, 0, 0, 0)
        )
        with patch.object(Path, "lstat", lambda p: record):
            self.assertEqual(portable.cached(), packages)
        for path, mode, owner in [
            (self.home.parent, stat.S_IFDIR | 0o777, 0),
            (self.home, stat.S_IFDIR | 0o770, os.getuid()),
            (self.home, stat.S_IFDIR | 0o700, os.getuid() + 1),
            (folder.parent, stat.S_IFLNK | 0o700, os.getuid()),
            (folder, stat.S_IFDIR | 0o755, os.getuid()),
            (packages, stat.S_IFLNK | 0o700, os.getuid()),
            (packages, stat.S_IFDIR | 0o775, os.getuid()),
        ]:
            bad = os.stat_result((mode, 0, 0, 1, owner, 0, 0, 0, 0, 0))
            with (
                self.subTest(path=path, mode=mode),
                patch.object(
                    Path,
                    "lstat",
                    lambda p, path=path, bad=bad: bad if path == p else record,
                ),
            ):
                self.assertIsNone(portable.cached())
