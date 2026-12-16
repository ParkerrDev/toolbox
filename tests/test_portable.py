import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from kit import ROOT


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
