"""Offline tests for the remaining 37 actions. No personal data or device I/O."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kit

kit.load()


class Special(unittest.TestCase):
    def test_special(self):

        import httpx
        import pymupdf as pdf

        from kit import media

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "source.pdf"
            with pdf.open() as doc:
                doc.new_page().insert_text((32, 72), "sample")
                doc.save(source)
            sample = base / "sample.txt"
            sample.write_text("sample")
            protected = base / "protected.pdf"
            kit.dispatch("pdf-protect", "", [source], {"new_password": "old"}, base)
            (base / "result.pdf").rename(protected)
            encrypted = base / "encrypted.bin"
            kit.dispatch("encrypt-file", "", [sample], {"password": "sample"}, base)
            sealed = kit.dispatch(
                "encrypt-text", "test", [], {"password": "sample"}, base
            )
            checked = set()
            for key, item in kit.ACTIONS.items():
                if item.kind not in {"secret", "interactive", "network"}:
                    continue
                with self.subTest(key=key), tempfile.TemporaryDirectory() as out:
                    opts = {}
                    if "password" in item.options:
                        opts["password"] = "old" if key.startswith("pdf") else "sample"
                    if "new_password" in item.options:
                        opts["new_password"] = "new"
                    if key == "totp-generator":
                        opts["secret"] = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
                    if key == "jwt-generator":
                        opts["secret"] = "abcdefgh" * 5
                    if key == "wifi-qr":
                        opts["ssid"] = "Test"
                    paths = [
                        {
                            "decrypt-file": encrypted,
                            "encrypt-file": sample,
                            "pdf-change-password": protected,
                            "pdf-unlock": protected,
                        }.get(key, source)
                    ]
                    text = sealed if key == "decrypt-text" else item.example or "sample"
                    if item.fn is media.capture:
                        with (
                            patch("kit.media.ff") as ff,
                            patch("subprocess.Popen") as spawn,
                        ):
                            proc = spawn.return_value.__enter__.return_value
                            proc.returncode = 0
                            kit.dispatch(key, text, [], opts, out)
                            self.assertTrue(ff.called or spawn.called)
                    elif item.kind == "network":
                        with patch("httpx.stream") as stream:
                            stream.return_value.__enter__.return_value = httpx.Response(
                                200,
                                content=b"ok",
                                request=httpx.Request("GET", "https://example.org"),
                            )
                            self.assertTrue(kit.dispatch(key, text, [], opts, out))
                            self.assertTrue(stream.called)
                    else:
                        r = kit.dispatch(key, text, paths, opts, out)
                        self.assertTrue(r or list(Path(out).iterdir()))
                        if key == "decrypt-file":
                            self.assertEqual(
                                (Path(out) / "decrypted.bin").read_text(), "sample"
                            )
                        if key == "pdf-unlock":
                            with pdf.open(Path(out) / "result.pdf") as doc:
                                self.assertFalse(doc.needs_pass)
                    checked.add(key)
            self.assertEqual(len(checked), 37)
