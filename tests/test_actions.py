import hashlib
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import pymupdf as pdf
from PIL import Image, ImageDraw, ImageFont

import kit

kit.load()
os.environ.setdefault(
    "TIKTOKEN_CACHE_DIR", str(Path.home() / ".cache/omarchy-toolbox/tokens")
)


def fixtures(root):
    f = root / "file ' (1) $ &.png"
    im = Image.new("RGB", (360, 240), "white")
    font = ImageFont.truetype(
        kit.command("fc-match", "-f", "%{file}", "sans").decode(), 36
    )
    ImageDraw.Draw(im).text((30, 80), "Toolbox 123", fill="black", font=font)
    im.save(f)
    im.save(root / "test.gif")
    for ext in ["jpg", "webp", "avif", "bmp"]:
        im.save(root / ("test." + ext))
    import pillow_heif

    pillow_heif.register_heif_opener()
    im.save(root / "test.heic")
    svg = root / "test.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24"><rect x="2" y="4" width="8" height="10"/></svg>'
    )
    doc = root / "in.pdf"
    with pdf.open() as src:
        for i in range(1, 4):
            page = src.new_page()
            page.insert_text((44, 55), "Example page " + str(i))
            page.insert_image(pdf.Rect(100, 100, 280, 220), filename=str(f))
        src.save(doc)
    with zipfile.ZipFile(root / "data.zip", "w") as z:
        z.writestr("sample.txt", "sample")
    kit.dispatch("qr-generator", "omarchy", [], {}, root)
    kit.dispatch("tone-generator", "", [], {}, root)
    kit.command(
        "ffmpeg",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=240x160:rate=12:duration=1",
        "-i",
        root / "signal.wav",
        "-shortest",
        "-c:v",
        "libx264",
        root / "clip.mp4",
    )
    from docx import Document
    from openpyxl import Workbook
    from pptx import Presentation

    word = Document()
    word.add_paragraph("Example")
    word.save(root / "test.docx")
    slides = Presentation()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "Example"
    slides.save(root / "test.pptx")
    book = Workbook()
    book.active.append(["Example", 1])
    book.save(root / "test.xlsx")
    return {
        "image": f,
        "pdf": doc,
        "audio": root / "signal.wav",
        "video": root / "clip.mp4",
        "file": f,
    }


def inputs(root, files, key, item):
    if key.startswith("svg"):
        return [root / "test.svg"]
    if key.startswith("font-") and key != "font-pairing":
        return [Path(kit.command("fc-match", "-f", "%{file}", "sans").decode())]
    if key.startswith("zip-") and key != "zip-create":
        return [root / "data.zip"]
    if key == "folder-inspector":
        return [root]
    if key == "qr-scanner":
        return [root / "qr-1.png"]
    if key.startswith("gif-") and key not in ("gif-maker", "gif-maker-media"):
        return [root / "test.gif"]
    if key.split("-")[0] in [
        "docx",
        "pptx",
        "xlsx",
        "heic",
        "jpg",
        "bmp",
        "avif",
        "webp",
    ]:
        return [root / ("test." + key.split("-")[0])]
    if item.kind in files:
        return [files[item.kind]] * (
            2
            if key
            in (
                "pdf-compare",
                "pdf-merge",
                "merge-pdf",
                "pdf-interleave",
                "image-compare",
                "image-comparison",
                "file-compare",
                "duplicate-files",
                "gif-maker",
                "gif-maker-media",
                "audio-joiner",
            )
            else 1
        )
    return []


class Actions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.files = fixtures(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)

    def test_catalog(self):
        self.assertEqual(set(kit.CAT), set(kit.ACTIONS))
        sources = [s for v in kit.CAT.values() for s in v["sources"]]
        self.assertEqual(len(sources), len(set(sources)))
        self.assertEqual(len(sources), 764)
        self.assertEqual(sum("jellykit.site/" in x for x in sources), 551)
        self.assertEqual(len(kit.CAT), 695)
        for key in kit.ACTIONS:
            self.assertIn(key, kit.search(key))

    def test_examples(self):
        count = 0
        for key, item in kit.ACTIONS.items():
            if item.kind in ("network", "secret", "interactive"):
                continue
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp)
                paths = inputs(self.root, self.files, key, item)
                text = kit.dispatch(key, item.example, paths, {}, out)
                results = list(out.iterdir())
                self.assertTrue(text.strip() or results, key)
                for f in results:
                    self.assertGreater(f.stat().st_size, 0)
                    if f.suffix in [".png", ".jpg", ".ico", ".gif", ".webp"]:
                        with Image.open(f) as im:
                            im.load()
                    if f.suffix == ".pdf":
                        with pdf.open(f) as doc:
                            self.assertGreater(len(doc), 0)
                    if f.suffix in [".mp4", ".mp3", ".wav"]:
                        info = kit.media.probe(f)
                        self.assertGreater(float(info["format"]["duration"]), 0)
                count += 1
        print(f"Executed {count} noninteractive examples")

    def test_text(self):
        self.assertEqual(
            kit.dispatch("sha256", "abc", [], {}, self.d),
            hashlib.sha256(b"abc").hexdigest(),
        )
        self.assertEqual(
            kit.dispatch("snake-case", "twoWords!", [], {}, self.d), "two_words"
        )
        self.assertEqual(kit.dispatch("binary-text", "01000001", [], {}, self.d), "A")
        self.assertEqual(kit.dispatch("percentage-change", "", [], {}, self.d), "25.0")
        self.assertEqual(
            json.loads(kit.dispatch("csv-to-json", 'a,b\n"one,two",3', [], {}, self.d)),
            [{"a": "one,two", "b": "3"}],
        )
        self.assertEqual(
            kit.dispatch(
                "working-days", "2026-01-05", [], {"end": "2026-01-12"}, self.d
            ),
            "5",
        )
        for key, text in [
            ("scientific-calculator", 'open("x")'),
            ("json-validator", "{"),
            ("xml-validator", "<!DOCTYPE x><x/>"),
        ]:
            with self.assertRaises((ValueError, KeyError)):
                kit.dispatch(key, text, [], {}, self.d)

    def test_edit(self):
        f = self.files["image"]
        before = f.read_bytes()
        kit.dispatch(
            "photo-editor",
            "",
            [f],
            {"crop": "0 0 60 100", "degrees": "90", "caption": "Hi"},
            self.d,
        )
        with Image.open(self.d / "edited.png") as im:
            self.assertEqual(im.size, (100, 60))
        self.assertEqual(f.read_bytes(), before)
        self.assertEqual(
            json.loads(
                kit.dispatch("qr-scanner", "", [self.root / "qr-1.png"], {}, self.d)
            ),
            ["omarchy"],
        )

    def test_pdf(self):
        src = self.files["pdf"]
        kit.dispatch("pdf-reorder", "", [src], {"pages": "3,1"}, self.d)
        with pdf.open(self.d / "result.pdf") as doc:
            self.assertEqual(len(doc), 2)
            self.assertIn("page 3", doc[0].get_text())
        kit.dispatch("pdf-redact", "", [src], {"find": "Example"}, self.d)
        with pdf.open(self.d / "marked.pdf") as doc:
            self.assertNotIn("Example", doc[0].get_text())

    def test_secret(self):
        o = {"password": "sample only"}
        sealed = kit.dispatch("encrypt-text", "secret", [], o, self.d)
        self.assertEqual(kit.dispatch("decrypt-text", sealed, [], o, self.d), "secret")
        with self.assertRaises(ValueError):
            kit.dispatch("decrypt-text", sealed, [], {"password": "wrong"}, self.d)
        kit.dispatch(
            "pdf-protect", "", [self.files["pdf"]], {"new_password": "test"}, self.d
        )
        with pdf.open(self.d / "result.pdf") as doc:
            self.assertTrue(doc.needs_pass)
            self.assertTrue(doc.authenticate("test"))

    def test_publish(self):
        source = self.files["image"]
        out = Path(kit.publish(source, self.d))
        next_path = Path(kit.publish(source, self.d))
        self.assertNotEqual(out, next_path)
        self.assertEqual(next_path.read_bytes(), source.read_bytes())
        bad = self.d / "bad.zip"
        with zipfile.ZipFile(bad, "w") as z:
            z.writestr("../escape", "bad")
        with self.assertRaises(ValueError):
            kit.dispatch("zip-extractor", "", [bad], {}, self.d)

    def test_media(self):
        kit.dispatch(
            "video-resize", "", [self.files["video"]], {"width": "120"}, self.d
        )
        streams = kit.media.probe(self.d / "video.mp4")["streams"]
        self.assertEqual(streams[0]["width"], 120)
        kit.dispatch(
            "audio-trimmer", "", [self.files["audio"]], {"seconds": "0.5"}, self.d
        )
        self.assertAlmostEqual(
            float(kit.media.probe(self.d / "audio.wav")["format"]["duration"]),
            0.5,
            places=2,
        )
