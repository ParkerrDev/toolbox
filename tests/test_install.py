import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import integrate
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
        actions = json.loads((kit.ROOT / "folio/manifest.json").read_text())["actions"]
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
