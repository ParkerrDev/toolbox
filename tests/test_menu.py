import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import kit
from kit.menu import Menu


class QuickMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kit.load()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.stage = self.base / "stage"
        self.stage.mkdir()
        self.session = Menu(self.stage)
        self.photo = self.base / "first $(foo) &.png"
        Image.new("RGB", (300, 200), "#305b61").save(self.photo)

    def event(self, id, **kw):
        page = self.session.handle({"id": id, **kw})
        self.assertNotIn("error", page)
        return page

    def pick(self, name):
        rows = self.session.page["rows"]
        return self.event(next(row["id"] for row in rows if row["name"] == name))

    def test_every_entry_routes_without_opening_an_application(self):
        with patch("kit.menu.worker", return_value="sample") as run:
            for key, action in kit.ACTIONS.items():
                with self.subTest(key=key):
                    run.reset_mock()
                    page = Menu(self.stage).handle({"key": key})
                    self.assertNotIn("error", page)
                    self.assertTrue(page.get("mode") or page["rows"])
                    self.assertTrue(page["title"])
                    if action.kind == "network" or action.fn.__name__ == "capture":
                        run.assert_not_called()

    def test_find_and_reuse(self):
        self.session.start()
        page = self.pick("JSON Formatter")
        self.assertEqual(page["mode"], "text")
        draft = '{"a":42}'
        self.event("tools", value=draft)
        self.assertEqual(self.pick("JSON Formatter")["value"], draft)
        formatted = self.event("submit", value=draft)["body"]
        self.assertIn('"a": 42', formatted)
        self.pick("Use in another tool")
        self.assertEqual(self.pick(kit.CAT["uppercase"]["name"])["value"], formatted)
        self.event("submit", value=formatted)
        self.assertEqual(self.pick("Undo last step")["body"], formatted)

    def test_error_recovery_and_copy(self):
        self.session.start("json-formatter")
        bad = self.session.handle({"id": "submit", "value": "{"})
        self.assertIn("error", bad)
        self.assertEqual(bad["value"], "{")
        value = '{"z":"<i>text</i>"}'
        result = self.event("submit", value=value)
        self.assertEqual(result["rows"][0]["name"], "Copy result")
        with patch("kit.menu.subprocess.run") as run:
            self.assertTrue(self.event("0")["close"])
            self.assertEqual(
                json.loads(run.call_args.kwargs["input"]), json.loads(value)
            )
            self.assertNotIn("text</i>", str(run.call_args.args))

    def test_masked_secrets_and_explicit_requests(self):
        with patch("kit.menu.worker", return_value="ok") as run:
            self.session.start("http-client")
            page = self.event("submit", value="https://example.org")
            run.assert_not_called()
            self.assertEqual(page["rows"][0]["name"], "Send request")
            self.event("run")
            run.assert_called_once()
            self.session.start("encrypt-text")
            page = self.event("submit", value="plaintext")
            self.assertEqual(page["mode"], "password")
            result = self.event("submit", value="test-password")
            self.assertNotIn("test-password", json.dumps(result))
            self.assertNotIn("test-password", json.dumps(self.event("back")))
            self.assertNotIn("encrypt-text", self.session.drafts)

    def test_inline_resize_collision_and_cleanup(self):
        self.session.start("image-resize", [self.photo])
        self.assertEqual(self.session.page["title"], "Width in pixels")
        page = self.event("submit", value="150")
        self.assertEqual(page["pixels"], [150, 100])
        self.assertEqual(page["rows"][0]["name"], "Save a copy")
        original = self.base / page["context"]
        original.write_bytes(b"keep me")
        saved = Path(self.event("save")["message"])
        self.assertNotEqual(saved, original)
        self.assertEqual(original.read_bytes(), b"keep me")
        with Image.open(saved) as im:
            self.assertEqual(im.size, (150, 100))
        with Image.open(self.photo) as im:
            self.assertEqual(im.size, (300, 200))

    def test_format_choice_and_crop(self):
        self.session.start("image-convert", [self.photo])
        page = self.pick("WEBP")
        self.assertTrue(page["context"].endswith(".webp"))
        self.pick("Use in another tool")
        page = self.pick("Photo Editor")
        self.assertTrue(page["crop"])
        self.event("region", value="5 10 80 50")
        page = self.event("run")
        self.assertEqual(page["pixels"], [80, 50])
        self.assertEqual(self.pick("Undo last step")["pixels"], [300, 200])

    def test_file_menu_preserves_selection_order(self):
        second = self.base / "next.png"
        second.write_bytes(self.photo.read_bytes())
        self.session.start("batch-resize")
        self.assertTrue(self.session.page["browser"])
        page = self.event("path", value=str(self.base))
        for path in (second, self.photo):
            row = next(r for r in page["rows"] if r["name"] == path.name)
            page = self.event(row["toggle"])
        self.pick("Use selected files")
        self.assertEqual(self.session.files, [second, self.photo])
        self.assertEqual(self.pick("Width")["value"], "1200")
        self.event("submit", value="90")
        self.assertEqual(self.event("run")["pixels"], [90, 60])
        self.assertEqual(len(self.session.outputs), 2)
        self.pick("Next file")
        self.assertEqual(self.session.index, 1)
        self.pick("Save to folder…")
        self.event("path", value=str(self.base))
        self.assertTrue(self.pick("Save here")["close"])

    def test_timer_back_and_invalid_inputs(self):
        self.session.start("timer")
        self.pick("Seconds")
        self.event("submit", value="60")
        self.assertEqual(self.event("run")["seconds"], 60)
        self.assertTrue(self.event("back")["run"])
        self.assertTrue(self.event("back")["close"])
        for key, files in [
            ("no-such-action", []),
            ("choose", ["relative"]),
            ("choose", ["/"] * 129),
        ]:
            self.assertIn(
                "error", Menu(self.stage).handle({"key": key, "files": files})
            )

    def test_launcher_only_summons_overlay(self):
        with patch("kit.command", return_value=b"ok\n") as ipc:
            kit.summon("photo-editor", [str(self.photo)])
        args = ipc.call_args.args
        self.assertEqual(
            args[:-1],
            ("omarchy-shell", "shell", "summon", "io.github.parkerrdev.toolbox"),
        )
        self.assertEqual(json.loads(args[-1])["files"], [str(self.photo)])

    def test_flow_protocol_cleans_up_on_eof(self):
        events = [
            {"key": "image-resize", "files": [str(self.photo)]},
            {"id": "submit", "value": "60"},
        ]
        proc = subprocess.run(
            [sys.executable, "-I", kit.ROOT / "launch.py", "flow"],
            env={**os.environ, "TMPDIR": str(self.base)},
            input="".join(json.dumps(e) + "\n" for e in events),
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
        )
        page, result = map(json.loads, proc.stdout.splitlines())
        self.assertEqual(page["mode"], "edit")
        self.assertEqual(result["pixels"], [60, 40])
        self.assertFalse(list(self.base.glob("toolbox-menu-*")))

    def test_markdown_preview_is_local_and_keeps_original_output(self):
        self.session.start("markdown-viewer")
        page = self.event(
            "submit",
            value="# Hello\n\n![photo](https://example.org/p.png)\n[Click](file:///tmp/a)",
        )
        self.assertTrue(page["styled"])
        self.assertIn("<h1>Hello</h1>", page["body"])
        self.assertNotIn("<img", page["body"])
        self.assertNotIn("href", page["body"])
        self.assertIn("example.org", self.session.result)

    def test_width_carried_into_advanced_settings(self):
        self.session.start("image-resize", [self.photo])
        self.event("0", value="360")
        self.assertEqual(self.pick("Width")["value"], "360")
