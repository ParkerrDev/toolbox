"""Run only on an isolated agent desk."""

import sys
import tempfile
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PySide6.QtTest import QTest

import kit
from kit.ui import C, W, Window

kit.load()
app = W.QApplication(["agent.toolbox"])
w = Window("json-formatter", [])
w.show()
QTest.qWait(200)
w.entry.setFocus()
w.entry.setPlainText('{"works":true}')
QTest.keyClick(w.entry, C.Qt.Key_Return, C.Qt.ControlModifier)
for _ in range(120):
    QTest.qWait(25)
    if w.result.toPlainText():
        break
assert '"works": true' in w.result.toPlainText(), w.result.toPlainText()
QTest.keyClick(w.entry, C.Qt.Key_K, C.Qt.ControlModifier)
w.query.setText("resize image")
assert w.list.count() >= 1
w.query.setText("photo editor")
assert w.key == "photo-editor"
assert w.fields["degrees"].text() == "0"
w.query.setText("json formatter")
assert w.entry.toPlainText() == '{"works":true}'
for key in (
    "image-resize",
    "resize-image",
    "image-blur",
    "pdf-merge",
    "merge-pdf",
    "json-schema",
    "base64-encoder",
    "qr-generator",
):
    w.filter("", key)
    assert w.key == key, (w.key, key)


with tempfile.TemporaryDirectory() as root:
    src = Path(root) / "test.png"
    Image.new("RGB", (240, 160), "blue").save(src)
    w.query.setText("image resize")
    w.set_files([src])
    w.filter("", "image-resize")
    width = w.fields["width"]
    width.setText("120")
    width.setFocus()
    QTest.keyClick(width, C.Qt.Key_Return, C.Qt.ControlModifier)
    for _ in range(120):
        QTest.qWait(25)
        if w.reuse.isVisible():
            break
    assert w.reuse.isVisible(), w.info.text()
    with Image.open(w.pages.currentData()) as im:
        assert im.size == (120, 80)
    w.use_result()
    assert w.files != [src]
    w.undo_edit()
    assert w.files == [src]
w.close()
print("keyboard and drafts passed")
