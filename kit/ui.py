"""On-demand Qt window. Keep codecs and conversions out of the GUI process."""

import json
import os
import signal
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from PySide6 import QtCore as C
from PySide6 import QtGui as G
from PySide6 import QtWidgets as W

from . import ACTIONS, CAT, ROOT, publish, search


def button(name, fn, shortcut=None):
    b = W.QPushButton(name)
    b.clicked.connect(fn)
    if shortcut:
        b.setShortcut(shortcut)
        b.setToolTip(shortcut)
    return b


def caption(text=""):
    w = W.QLabel(text)
    w.setTextFormat(C.Qt.PlainText)
    w.setWordWrap(True)
    return w


def theme():
    path = Path.home() / ".local/state/omarchy/current/theme/colors.toml"
    try:
        colors = tomllib.loads(path.read_text())
    except (OSError, ValueError):
        colors = {}

    def color(k, fallback):
        value = G.QColor(colors.get(k, fallback))
        return value.name() if value.isValid() else fallback

    bg = color("background", "#1c2027")
    fg = color("foreground", "#e7eaf0")
    panel = color("lighter_background", "#282e38")
    selected = color("selection", "#344763")
    accent = color("accent", "#4472ab")
    muted = color("dark_foreground", "#a5adba")
    ink = "#121212" if G.QColor(accent).lightness() > 155 else "white"
    return f"""
    QWidget {{background:{bg};color:{fg};font-size:14px;}}
    QLineEdit,QPlainTextEdit,QTextEdit,QComboBox,QListWidget,QPushButton {{background:{panel};border:1px solid transparent;border-radius:8px;padding:8px;selection-background-color:{selected};selection-color:{fg};}}
    QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QPushButton:focus {{border-color:{accent};}}
    QPlainTextEdit {{font-family:monospace;}}
    QPushButton {{padding:8px 14px;font-weight:600;}}
    QPushButton:disabled {{color:{muted};}}
    QPushButton:hover,QListWidget::item:selected {{background:{selected};color:{fg};}}
    QListWidget {{padding:4px;background:transparent;outline:none;}}
    QListWidget::item {{padding:8px 6px;border-radius:6px;}}
    QLabel#title {{font-size:23px;font-weight:650;}}
    QLabel#info {{color:{muted};font-size:13px;}}
    QPushButton#primary {{background:{accent};color:{ink};}}
    QPushButton#primary:hover {{border:1px solid {fg};}}
    QScrollArea {{border:none;}}
    QSplitter::handle {{background:{panel};}}
    """


class Canvas(W.QLabel):
    def __init__(self, window):
        super().__init__()
        self.win = window
        self.setAlignment(C.Qt.AlignCenter)
        self.setMinimumSize(100, 100)
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        self.band = W.QRubberBand(W.QRubberBand.Rectangle, self)
        self.start = None

    def show_path(self, path):
        self.clear()
        self.image = G.QImage(str(path))
        self.fit()

    def fit(self):
        if hasattr(self, "image") and not self.image.isNull():
            self.setPixmap(
                G.QPixmap.fromImage(self.image).scaled(
                    self.size(), C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation
                )
            )

    def resizeEvent(self, event):
        self.fit()

    def mousePressEvent(self, event):
        if self.pixmap() is None or self.pixmap().isNull():
            return
        self.start = event.position().toPoint()
        if {"region", "crop"} & self.win.fields.keys():
            self.band.setGeometry(C.QRect(self.start, C.QSize()))
            self.band.show()

    def mouseMoveEvent(self, event):
        if self.start is not None:
            self.band.setGeometry(
                C.QRect(self.start, event.position().toPoint()).normalized()
            )

    def mouseReleaseEvent(self, event):
        if self.start is None:
            return
        pix = self.pixmap()
        offset = C.QPoint(
            (self.width() - pix.width()) // 2, (self.height() - pix.height()) // 2
        )
        rect = (
            C.QRect(self.start, event.position().toPoint())
            .normalized()
            .translated(-offset)
            .intersected(pix.rect())
        )
        self.start = None
        self.band.hide()
        if rect.isEmpty():
            return
        scale = self.image.width() / pix.width()
        x, y, w, h = [
            round(x * scale) for x in (rect.x(), rect.y(), rect.width(), rect.height())
        ]
        if self.win.key == "image-color-picker":
            self.win.result.show()
            self.win.result.setPlainText(
                self.image.pixelColor(
                    min(x, self.image.width() - 1), min(y, self.image.height() - 1)
                ).name()
            )
            self.win.copy.setEnabled(True)
        for name in ("region", "crop"):
            if name in self.win.fields and min(w, h) > 1:
                self.win.fields[name].setText(f"{x} {y} {w} {h}")


class Window(W.QWidget):
    def __init__(self, key, paths):
        super().__init__()
        self.setWindowTitle("Toolbox")
        self.setAcceptDrops(True)
        self.resize(1020, 700)
        self.files = [Path(x) for x in paths]
        self.key = ""
        self.fields = {}
        self.drafts = {}
        self.history = []
        self.staging = tempfile.TemporaryDirectory(prefix="toolbox-")
        self.out = None
        self.job = C.QProcess(self)
        self.job.setUnixProcessParameters(C.QProcess.UnixProcessFlag.CreateNewSession)
        self.job.finished.connect(self.finish)
        self.deadline = C.QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self.cancel)
        self.clock = C.QTimer(self)
        self.clock.timeout.connect(self.tick)
        outer = W.QHBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)
        outer.setSpacing(20)
        left = W.QWidget()
        left.setFixedWidth(254)
        nav = W.QVBoxLayout(left)
        nav.setContentsMargins(0, 0, 0, 0)
        self.query = W.QLineEdit()
        self.query.setPlaceholderText("Find a tool   Ctrl+K")
        self.query.setClearButtonEnabled(True)
        self.list = W.QListWidget()
        self.list.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        nav.addWidget(self.query)
        nav.addWidget(self.list)
        nav.addWidget(button("Open files…", self.browse, "Ctrl+O"))
        outer.addWidget(left)
        self.body = W.QVBoxLayout()
        self.body.setSpacing(12)
        outer.addLayout(self.body, 1)
        self.title = caption()
        self.title.setObjectName("title")
        self.body.addWidget(self.title)
        files = W.QHBoxLayout()
        self.selected = caption()
        self.selected.setObjectName("info")
        files.addWidget(self.selected, 1)
        self.clear = button("Clear", lambda: self.set_files([]))
        files.addWidget(self.clear)
        self.reuse = button("Use result", self.use_result)
        self.undo = button("Undo", self.undo_edit)
        files.addWidget(self.reuse)
        files.addWidget(self.undo)
        self.paste = button("Paste image", self.paste_image)
        files.addWidget(self.paste)
        self.body.addLayout(files)
        self.split = W.QSplitter(C.Qt.Horizontal)
        self.body.addWidget(self.split, 1)
        self.scroll = W.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setMinimumWidth(200)
        self.split.addWidget(self.scroll)
        self.work = W.QSplitter(C.Qt.Vertical)
        self.split.addWidget(self.work)
        self.split.setStretchFactor(1, 1)
        self.entry = W.QPlainTextEdit()
        self.entry.setAcceptDrops(False)
        self.work.addWidget(self.entry)
        self.canvas = Canvas(self)
        self.work.addWidget(self.canvas)
        self.rendered = W.QTextBrowser()
        self.rendered.setOpenLinks(False)
        self.rendered.hide()
        self.work.addWidget(self.rendered)
        self.result = W.QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setPlaceholderText("Result")
        self.work.addWidget(self.result)
        self.pages = W.QComboBox()
        self.pages.currentIndexChanged.connect(self.show_file)
        self.body.addWidget(self.pages)
        footer = W.QHBoxLayout()
        self.info = caption()
        self.info.setObjectName("info")
        footer.addWidget(self.info, 1)
        self.copy = button("Copy", self.copy_result, "Ctrl+Shift+C")
        self.save = button("Save copy…", self.save_results, "Ctrl+S")
        self.go = button("Run", self.submit, "Ctrl+Return")
        self.go.setObjectName("primary")
        for b in [self.copy, self.save, self.go]:
            footer.addWidget(b)
        self.body.addLayout(footer)
        self.query.textChanged.connect(self.filter)
        self.query.returnPressed.connect(self.choose)
        self.list.currentItemChanged.connect(self.select)
        G.QShortcut(G.QKeySequence("Ctrl+K"), self, activated=self.focus_search)
        G.QShortcut(G.QKeySequence("Escape"), self, activated=self.escape)
        self.entry.installEventFilter(self)
        self.list.installEventFilter(self)
        self.result.installEventFilter(self)
        self.query.installEventFilter(self)
        self.filter("", key)
        if key == "choose":
            self.focus_search()
        elif self.entry.isVisibleTo(self):
            self.entry.setFocus()

    def eventFilter(self, obj, event):
        if event.type() in (C.QEvent.ShortcutOverride, C.QEvent.KeyPress):
            if (
                event.key() in (C.Qt.Key_Return, C.Qt.Key_Enter)
                and event.modifiers() & C.Qt.ControlModifier
            ):
                event.accept()
                if event.type() == C.QEvent.KeyPress:
                    self.submit()
                return True
            if (
                obj is self.query
                and event.key() in (C.Qt.Key_Up, C.Qt.Key_Down)
                and event.type() == C.QEvent.KeyPress
            ):
                step = 1 if event.key() == C.Qt.Key_Down else -1
                self.list.setCurrentRow(
                    max(0, min(self.list.count() - 1, self.list.currentRow() + step))
                )
                return True
        return super().eventFilter(obj, event)

    def focus_search(self):
        self.query.setFocus()
        self.query.selectAll()

    def choose(self):
        if self.entry.isVisible():
            self.entry.setFocus()
        elif self.fields:
            next(iter(self.fields.values())).setFocus()
        else:
            self.go.setFocus()

    def escape(self):
        if self.job.state() != C.QProcess.NotRunning:
            self.cancel()
        elif self.query.text():
            self.query.clear()
        else:
            self.close()

    def filter(self, q, key="choose"):
        if self.job.state() != C.QProcess.NotRunning:
            return
        keys = search(q, self.files)
        if key in keys:
            keys.remove(key)
            keys.insert(0, key)
        # Keep the first result, including the requested Folio target.
        by_name = {}
        for action in keys:
            by_name.setdefault(CAT[action]["name"].casefold(), action)
        keys = list(by_name.values())
        self.list.blockSignals(True)
        self.list.clear()
        for k in keys:
            row = W.QListWidgetItem(CAT[k]["name"])
            row.setData(C.Qt.UserRole, k)
            row.setToolTip(CAT[k]["name"])
            self.list.addItem(row)
        self.list.blockSignals(False)
        if keys:
            self.list.setCurrentRow(0)
        else:
            self.info.setText("No matches")
        self.go.setEnabled(bool(keys))
        if not keys:
            self.reuse.hide()
            self.undo.hide()
            self.copy.setEnabled(False)
            self.save.setEnabled(False)

    def select(self, row):
        if not row:
            return
        key = row.data(C.Qt.UserRole)
        if self.key and ACTIONS[self.key].kind != "secret":
            self.drafts[self.key] = (self.entry.toPlainText(), self.values())
        self.key = key
        item = ACTIONS[key]
        self.reuse.hide()
        self.undo.setVisible(bool(self.history))
        if self.out:
            import shutil

            shutil.rmtree(self.out, ignore_errors=True)
            self.out = None
        self.title.setText(CAT[key]["name"])
        self.title.setToolTip(CAT[key]["group"].title())
        self.clock.stop()
        self.fields = {}
        self.pages.clear()
        self.pages.hide()
        self.canvas.hide()
        self.rendered.hide()
        self.result.clear()
        self.result.show()
        self.copy.setEnabled(False)
        self.save.setEnabled(False)
        text, values = self.drafts.get(key, ("", item.defaults()))
        self.entry.setPlainText(text)
        self.entry.setPlaceholderText(item.example or "Paste text or drop a file")
        if self.files and item.kind == "text" and not text and len(self.files) == 1:
            source = self.files[0]
            try:
                if source.is_file() and source.stat().st_size <= 1024**2:
                    content = source.read_text()
                    if "\0" not in content:
                        self.entry.setPlainText(content)
            except (UnicodeError, OSError):
                pass
        self.entry.setVisible(
            item.kind == "text"
            or bool(item.example)
            or key in ("encrypt-text", "decrypt-text")
        )
        self.selected.setText(
            f"{len(self.files)} selected  ·  {self.files[0].name[:50]}"
            if self.files
            else "Drop files here or press Ctrl+O"
        )
        self.selected.setToolTip("\n".join(str(x) for x in self.files))
        self.clear.setVisible(bool(self.files))
        self.paste.setVisible(item.kind == "image")
        panel = W.QWidget()
        form = W.QVBoxLayout(panel)
        form.setContentsMargins(0, 0, 10, 0)
        for name, default in item.options.items():
            label = name.replace("_", " ").capitalize()
            if name in ("region", "crop"):
                label += " (x y w h)"
            if isinstance(default, tuple):
                field = W.QComboBox()
                field.addItems(default)
                field.setCurrentText(values[name])
            else:
                field = W.QLineEdit(values[name])
                if name in ("password", "new_password", "secret"):
                    field.setEchoMode(W.QLineEdit.Password)
            field.setAccessibleName(label)
            field.installEventFilter(self)
            self.fields[name] = field
            form.addWidget(caption(label))
            form.addWidget(field)
        form.addStretch()
        self.scroll.setWidget(panel)
        self.scroll.setVisible(bool(item.options))
        self.split.setSizes([218, 480])
        self.go.setText("Run")
        hint = "Ctrl+Enter to run"
        if item.kind == "image":
            hint = "Preview a copy"
            if self.files and self.files[0].is_file():
                self.canvas.show_path(self.files[0])
                self.canvas.setVisible(not self.canvas.image.isNull())
                self.result.setVisible(self.canvas.image.isNull())
                if "region" in self.fields or "crop" in self.fields:
                    hint = "Drag to select a crop or region"
                if key == "image-color-picker":
                    hint = "Click a pixel or run for a palette"
            self.go.setText("Preview")
        if item.kind == "network":
            hint = {
                "ip-location": "Sends this IP to ipinfo.io",
                "what-is-my-ip": "Contacts api.ipify.org",
            }.get(key, "Connects to the URL above")
            self.go.setText("Connect")
        if item.kind == "interactive":
            self.go.setText("Start")
            if "record" in key or key == "webcam-photo":
                hint = "Uses your " + key.split("-")[0] + " when started"
        if key == "pdf-sign":
            hint = "Adds a typed signature only"
        if key == "image-watermark-remover":
            hint = "Blurs the selected rectangle"
        if key == "remove-background":
            hint = "Uses the top-left pixel as the background color"
        if key == "pdf-watermark-remover":
            hint = "Removes matching text, including other occurrences"
        if (
            key in ("photo-editor", "image-combine", "images-to-pdf")
            and len(self.files) > 1
        ):
            hint = (
                "First image is the base. Remaining images are layers."
                if key == "photo-editor"
                else "Files follow selection order."
            )
        if key == "pdf-redact":
            hint = "Matches selectable text only. Review the saved PDF."
        if key in (
            "html-preview",
            "javascript-playground",
            "css-playground",
            "html-playground",
        ):
            hint = "Opens a local browser preview. Use trusted input."
        self.info.setText(hint)

    def values(self):
        return {
            k: f.currentText() if isinstance(f, W.QComboBox) else f.text()
            for k, f in self.fields.items()
        }

    def use_result(self):
        if not self.out or not self.pages.currentData():
            return
        if len(self.history) >= 20:
            self.info.setText("Save a copy to continue after 20 edits")
            return
        self.history.append(self.files)
        chosen = Path(self.pages.currentData())
        self.out = None
        self.files = [chosen]
        self.fields = {}
        self.key = ""
        self.drafts.pop(self.list.currentItem().data(C.Qt.UserRole), None)
        self.select(self.list.currentItem())
        self.save.setEnabled(True)
        self.info.setText("Result is now the input. The original is unchanged.")

    def undo_edit(self):
        if self.history:
            self.files = self.history.pop()
            self.select(self.list.currentItem())

    def browse(self):
        files, _ = W.QFileDialog.getOpenFileNames(self, "Select files")
        if files:
            self.set_files(files)

    def set_files(self, files):
        if self.job.state() != C.QProcess.NotRunning:
            return
        if len(files) > 128:
            self.info.setText("Select up to 128 files")
            return
        self.history.clear()
        self.files = [Path(x) for x in files]
        # Keep drafts when switching tools. A new selection has its own input.
        for k in list(self.drafts):
            if ACTIONS[k].kind == "text":
                self.drafts.pop(k)
        if self.key and ACTIONS[self.key].kind == "text":
            self.entry.clear()
        self.filter(self.query.text(), self.key)

    def paste_image(self):
        image = W.QApplication.clipboard().image()
        if image.isNull():
            self.info.setText("No image on the clipboard")
            return
        path = Path(self.staging.name) / "clipboard.png"
        image.save(str(path))
        self.set_files([path])

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.set_files(
            [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        )

    def tick(self):
        elapsed = int(time.monotonic() - self.started)
        n = elapsed if self.key == "stopwatch" else max(0, self.seconds - elapsed)
        self.result.setPlainText(f"{n // 3600:02}:{n // 60 % 60:02}:{n % 60:02}")
        if n == 0 and self.key != "stopwatch":
            self.clock.stop()
            self.go.setText("Start")
            W.QApplication.beep()
            self.info.setText("Time is up")

    def submit(self):
        if not self.go.isEnabled():
            return
        if self.clock.isActive():
            self.clock.stop()
            self.go.setText("Start")
            return
        if self.job.state() != C.QProcess.NotRunning:
            self.cancel()
            return
        item = ACTIONS[self.key]
        if item.fn.__name__ == "timer":
            try:
                self.seconds = item.fn(self.key, "", [], self.values(), None)
            except ValueError as e:
                self.info.setText(str(e))
                return
            self.started = time.monotonic()
            self.go.setText("Stop")
            self.clock.start(200)
            self.tick()
            return
        if self.out:
            import shutil

            shutil.rmtree(self.out, ignore_errors=True)
        self.out = Path(tempfile.mkdtemp(dir=self.staging.name))
        data = [
            self.key,
            self.entry.toPlainText(),
            list(map(str, self.files)),
            self.values(),
            str(self.out),
        ]
        self.pages.clear()
        self.pages.hide()
        self.result.clear()
        self.busy(True)
        self.info.setText("Working…")
        self.job.start(sys.executable, ["-I", str(ROOT / "launch.py"), "worker"])
        if not self.job.waitForStarted(1000):
            self.busy(False)
            self.info.setText("Could not start worker")
            return
        self.job.write(json.dumps(data).encode())
        self.job.closeWriteChannel()
        self.deadline.start(115000)

    def busy(self, value):
        for w in (
            self.query,
            self.list,
            self.scroll,
            self.entry,
            self.clear,
            self.paste,
        ):
            w.setEnabled(not value)
        self.reuse.hide()
        self.undo.setEnabled(not value)
        self.copy.setEnabled(False)
        self.save.setEnabled(False)
        self.go.setText("Cancel" if value else "Run")

    def cancel(self):
        pid = self.job.processId()
        if pid:
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                self.job.kill()

    def finish(self, code, status):
        self.deadline.stop()
        self.busy(False)
        error = bytes(self.job.readAllStandardError()).decode(errors="replace")
        text = bytes(self.job.readAllStandardOutput()).decode(errors="replace")
        if code or status == C.QProcess.CrashExit:
            self.info.setText("Could not complete")
            self.result.show()
            self.result.setPlainText(error[-800:] or "Cancelled")
            return
        self.result.setPlainText(text)
        self.result.setVisible(bool(text))
        if self.key in ("markdown-viewer", "markdown-editor", "markdown-preview"):
            import re

            self.result.hide()
            self.rendered.setHtml(re.sub("<img[^>]*>", "", text))
            self.rendered.show()
        if ACTIONS[self.key].kind == "image":
            self.go.setText("Preview")
        outputs = sorted(self.out.iterdir())
        for f in outputs:
            self.pages.addItem(f.name, str(f))
        self.pages.setVisible(len(outputs) > 1)
        self.reuse.setVisible(
            bool(outputs)
            and ACTIONS[self.key].kind in ("image", "pdf", "audio", "video")
        )
        if not outputs and not text:
            self.canvas.hide()
        if not self.canvas.isVisible() and not text:
            self.result.show()
            self.result.setPlainText("\n".join(f.name for f in outputs) or "No results")
        self.save.setEnabled(bool(text or outputs))
        self.copy.setEnabled(bool(text) or self.canvas.isVisible())
        self.info.setText(
            ("1 file ready" if len(outputs) == 1 else f"{len(outputs)} files ready")
            if outputs
            else "Ready"
            if text
            else "No results"
        )
        if (
            outputs
            and outputs[0].suffix == ".html"
            and self.key
            in (
                "keyboard-tester",
                "screen-test",
                "browser-info",
                "user-agent",
                "html-playground",
                "javascript-playground",
                "css-playground",
                "html-preview",
            )
        ):
            G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(str(outputs[0])))

    def show_file(self, index):
        if index < 0:
            return
        path = Path(self.pages.itemData(index))
        display = path.suffix.lower() in (
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".bmp",
            ".gif",
            ".ico",
        )
        self.canvas.setVisible(display)
        if display:
            self.canvas.show_path(path)

    def copy_result(self):
        if self.canvas.isVisible() and not self.result.isVisible():
            W.QApplication.clipboard().setImage(self.canvas.image)
        else:
            W.QApplication.clipboard().setText(self.result.toPlainText())
        self.info.setText("Copied")

    def save_results(self):
        original = self.history[0] if self.history else self.files
        base = (
            original[0].parent
            if original and self.staging.name not in str(original[0])
            else Path.home()
        )
        folder = W.QFileDialog.getExistingDirectory(self, "Save copies in", str(base))
        if not folder:
            return
        try:
            if not self.out and self.history:
                path = publish(self.files[0], Path(folder))
                self.info.setText("Saved " + Path(path).name)
                return
            if not any(self.out.iterdir()):
                (self.out / "result.txt").write_text(self.result.toPlainText())
            paths = [publish(p, Path(folder)) for p in self.out.iterdir()]
            self.info.setText(f"Saved {len(paths)} in {Path(folder).name}")
            self.info.setToolTip("\n".join(paths))
        except OSError as e:
            self.info.setText(str(e))

    def closeEvent(self, e):
        self.cancel()
        self.job.waitForFinished(1500)
        self.staging.cleanup()
        e.accept()


def open_window(key, files):
    app = W.QApplication(["omarchy-toolbox"])
    app.setStyle("Fusion")
    app.setStyleSheet(theme())
    window = Window(key, files)
    window.show()
    app.exec()
