import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import integrate
import journal
import kit


class Desktop(unittest.TestCase):
    def test_menu(self):
        for content in [
            "{}",
            '{\n // A\n "a":{"label":"A"},\n}',
            '{"items":{"a":{"action":"test"}}}',
        ]:
            merged = integrate.updated(content)
            self.assertEqual(integrate.updated(merged), merged)
            self.assertEqual(integrate.updated(merged, True), content)
            with self.assertRaises(ValueError):
                integrate.updated(merged.replace("Photo Editor", "Modified"))
        with self.assertRaises(ValueError):
            integrate.updated('{"toolbox":{}}')
        with self.assertRaises(ValueError):
            integrate.updated("invalid")
        kit.load()
        aliases = {
            k for v in integrate.menu().values() for k in v.get("searchTerms", [])
        }
        self.assertTrue(kit.CAT.keys() <= aliases)
        for x in integrate.menu().values():
            if x.get("action"):
                self.assertIn(x["action"].split()[1], set(kit.ACTIONS) | {"choose"})
        actions = json.loads((kit.ROOT / "folio/actions.json").read_text())["actions"]
        for item in actions:
            for target in item.get("targets", []):
                self.assertIn(target["id"], kit.ACTIONS)

    def test_reversible(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, {"XDG_DATA_HOME": temp}),
        ):
            home = Path(temp)
            dest = home / "runtime"
            m = home / ".config/omarchy/extensions/omarchy-menu.jsonc"
            m.parent.mkdir(parents=True)
            original = ' {\n  // keep this\n  "personal":{"label":"Mine"},\n}\n'
            m.write_text(original)
            integrate.change(home, dest, agents=True)
            integrate.change(home, dest, agents=True)
            folio = home / "folio/plugins/omarchy-toolbox/manifest.json"
            self.assertTrue(folio.is_file())
            prev = folio.read_bytes()
            folio.write_text("{}")
            with self.assertRaises(FileExistsError):
                integrate.change(home, dest, remove=True)
            folio.write_bytes(prev)
            integrate.change(home, dest, remove=True)
            self.assertFalse(folio.exists())
            self.assertEqual(m.read_text(), original)

    def test_failed_setup_restores_every_file(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, {"XDG_DATA_HOME": temp}),
        ):
            home = Path(temp)
            dest = home / "runtime"
            m = home / ".config/omarchy/extensions/omarchy-menu.jsonc"
            m.parent.mkdir(parents=True)
            m.write_text('{"personal":{"label":"Mine"}}\n')
            integrate.change(home, dest)
            tracked = [
                m,
                dest / "integration.json",
                *map(Path, json.loads((dest / "integration.json").read_text())),
            ]
            snapshot = {path: path.read_bytes() for path in tracked}
            folio = home / "folio/plugins/omarchy-toolbox/manifest.json"
            folio.unlink()
            state = json.loads((dest / "integration.json").read_text())
            del state[str(folio)]
            (dest / "integration.json").write_text(json.dumps(state))
            snapshot[dest / "integration.json"] = (
                dest / "integration.json"
            ).read_bytes()
            plugins = {integrate.ID: {"kinds": ["overlay"], "enabled": True}}
            with (
                patch.object(integrate, "shell_plugins", return_value=plugins),
                patch.object(integrate, "refresh_menu", side_effect=RuntimeError),
                patch.object(integrate, "restore_shell") as restore,
            ):
                with self.assertRaises(RuntimeError):
                    integrate.change(home, dest, live=True)
                restore.assert_called_once_with(True)
            self.assertFalse(folio.exists())
            for path, data in snapshot.items():
                if path != folio:
                    self.assertEqual(path.read_bytes(), data, path)
            real = integrate.Journal.write

            def fail_on_menu(journal, path, *args):
                if path == m:
                    raise OSError("disk full")
                return real(journal, path, *args)

            with patch.object(integrate.Journal, "write", fail_on_menu):
                with self.assertRaises(OSError):
                    integrate.change(home, dest, remove=True)
            for path, data in snapshot.items():
                if path != folio:
                    self.assertEqual(path.read_bytes(), data, path)
            self.assertTrue((home / ".local/bin/omarchy-toolbox").is_symlink())

    def test_interrupted_setup_is_undone_from_its_record(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, {"XDG_DATA_HOME": temp}),
        ):
            home = Path(temp)
            dest = home / "runtime"
            m = home / ".config/omarchy/extensions/omarchy-menu.jsonc"
            m.parent.mkdir(parents=True)
            m.write_text('{"personal":{"label":"Mine"}}\n')
            record = home / "txn/journal.json"

            def killed(*_):
                raise KeyboardInterrupt

            # The process dies after every file is written, with no chance to
            # undo in memory. Only the record on disk is left.
            with (
                patch.object(integrate.Journal, "undo", lambda _: None),
                patch.object(integrate, "refresh_menu", killed),
                patch.object(integrate, "shell_plugins", return_value={}),
                patch.object(integrate, "restore_shell"),
                self.assertRaises(KeyboardInterrupt),
            ):
                integrate.change(home, dest, live=True, record=record)
            folio = home / "folio/plugins/omarchy-toolbox/manifest.json"
            self.assertTrue(folio.exists())
            self.assertIn("toolbox", m.read_text())
            journal.restore(record)
            self.assertFalse(folio.exists())
            self.assertFalse((home / ".local/bin/omarchy-toolbox").is_symlink())
            self.assertEqual(m.read_text(), '{"personal":{"label":"Mine"}}\n')
            journal.restore(record)
            self.assertEqual(m.read_text(), '{"personal":{"label":"Mine"}}\n')

    def test_single_marketplace_manifest(self):
        manifests = list(kit.ROOT.glob("*/manifest.json"))
        self.assertEqual(manifests, [])
        entry = json.loads((kit.ROOT / "manifest.json").read_text())
        self.assertEqual(entry["id"], integrate.ID)
        self.assertTrue((kit.ROOT / entry["entryPoints"]["overlay"]).is_file())
        self.assertTrue((kit.ROOT / "plugin/toolbox.svg").is_file())
        self.assertTrue((kit.ROOT / "preview.webp").is_file())

    def test_marketplace_checkout_stays_owned_by_omarchy(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, {"XDG_DATA_HOME": temp}),
        ):
            home = Path(temp)
            dest = home / "runtime"
            root = home / ".config/omarchy/plugins" / integrate.ID
            root.mkdir(parents=True)
            shutil.copy(kit.ROOT / "manifest.json", root)
            for path in ("plugin", "folio"):
                shutil.copytree(kit.ROOT / path, root / path)
            with patch.object(kit, "ROOT", root):
                integrate.change(home, dest)
                qml = root / "plugin/Toolbox.qml"
                qml.write_text("custom")
                integrate.change(home, dest)
                self.assertTrue((home / ".local/bin/omarchy-toolbox").is_symlink())
                integrate.change(home, dest, remove=True)
                self.assertEqual(qml.read_text(), "custom")
                self.assertTrue((root / "manifest.json").is_file())
                self.assertFalse((home / ".local/bin/omarchy-toolbox").is_symlink())
                self.assertFalse(
                    (home / "folio/plugins/omarchy-toolbox/manifest.json").exists()
                )
