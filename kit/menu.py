"""One short-lived session per quick menu. The shell only sees the current step."""

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from functools import partial
from itertools import islice
from pathlib import Path

from . import ACTIONS, CAT, MAX_TEXT, portable, publish, search, worker

PRIVATE = {"password", "new_password", "secret"}
RASTER = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".avif",
    ".bmp",
    ".ico",
    ".tiff",
    ".svg",
    ".heic",
}
BROWSER = {
    "html-preview",
    "javascript-playground",
    "css-playground",
    "html-playground",
    "keyboard-tester",
    "browser-info",
    "user-agent",
    "screen-test",
}


def selection(paths):
    if not paths:
        return "Choose files"
    return paths[0].name if len(paths) == 1 else f"{len(paths)} selected"


def label(key):
    return key.replace("_", " ").replace("-", " ").capitalize()


def markdown_preview(rendered):
    # MarkdownIt escapes raw tags. Only allow basic formatting, never image or
    # link attributes, so the compositor cannot load external resources.
    allowed = {
        "p",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "strong",
        "em",
        "pre",
        "code",
        "li",
        "ul",
        "ol",
        "br",
    }

    def tag(match):
        return match[0] if match[0].strip("</>") in allowed else ""

    return re.sub(r"<[^>]*(?:>|$)", tag, rendered[:16384])[:4096]


def thumbnail(path, dest):
    if path.suffix.lower() == ".pdf":
        import pymupdf

        with pymupdf.open(path) as doc:
            page = doc[0]
            scale = min(960 / page.rect.width, 540 / page.rect.height)
            page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(dest)
            return {"image": dest.as_uri(), "size": f"{len(doc)} pages"}
    if path.suffix.lower() in RASTER:
        from .images import load_image

        im = load_image(path)
        w, h = im.size
        im.thumbnail((960, 540))
        im.convert("RGBA").save(dest)
        return {"image": dest.as_uri(), "pixels": [w, h], "size": f"{w} × {h}"}
    return {}


class Menu:
    def __init__(self, tmp):
        self.tmp = Path(tmp)
        self.files = []
        self.key = "choose"
        self.history = []
        self.previews = {}
        self.drafts = {}
        self.page = {}
        self.handlers = {}
        self.origin = None
        self.seed = ""
        self.direct = False

    def start(self, key="choose", files=()):
        if key != "choose" and key not in ACTIONS:
            raise ValueError("Unknown tool")
        if len(files) > 128 or any(not Path(p).is_absolute() for p in files):
            raise ValueError("Choose up to 128 local files")
        self.files = list(map(Path, files))
        self.direct = key != "choose"
        if key == "choose":
            self.tools()
        else:
            self.select(key)

    def show(self, back=None, **fields):
        self.handlers = {"tools": self.tools}
        self.page = {
            "title": CAT[self.key]["name"] if self.key in CAT else "Toolbox",
            "rows": [],
            "back": bool(back),
            **fields,
        }
        if back:
            self.handlers["back"] = back

    def row(self, name, action, detail="", icon="", terms="", shortcut=None):
        row = {
            "id": str(len(self.page["rows"])),
            "name": name,
            "detail": str(detail),
            "icon": icon,
            "terms": terms,
        }
        self.page["rows"].append(row)
        self.handlers[row["id"]] = action
        if shortcut:
            self.handlers[shortcut] = action
            self.page[shortcut] = True
        return row

    def handle(self, event):
        name = event.get("id")
        value = event.get("value", "")
        try:
            if (
                self.page.get("mode") == "text"
                and "value" in event
                and name in ("tools", "back", "browse", "0")
                and self.item.kind != "secret"
            ):
                if len(value.encode()) <= MAX_TEXT:
                    self.text = value
            if name == "0" and self.page.get("quickWidth") and "value" in event:
                if len(value) > 8192:
                    raise ValueError("Check the width")
                self.options["width"] = value
            if "key" in event:
                self.start(event["key"], event.get("files", []))
            elif name == "back" and name not in self.handlers:
                self.page = {"close": True}
            elif name in self.handlers:
                if name in ("submit", "region", "path"):
                    if not isinstance(value, str) or len(value.encode()) > MAX_TEXT:
                        raise ValueError("Paste up to 1 MiB")
                    self.handlers[name](value)
                else:
                    self.handlers[name]()
            else:
                raise ValueError("Choose an item in this menu")
        except (
            ValueError,
            TypeError,
            OSError,
            RuntimeError,
            subprocess.SubprocessError,
        ) as e:
            if not self.page:
                self.show()
            self.page["error"] = (
                str(e).strip()[:260] or "Could not complete this action"
            )
            if self.page.get("mode") in ("text", "edit"):
                self.page["value"] = value[:MAX_TEXT]
        return self.page

    def previous(self):
        return None if self.direct else self.tools

    def tools(self):
        self.direct = False
        if self.key in ACTIONS and self.item.kind != "secret":
            self.drafts[self.key] = (self.text, self.options.copy())
        self.key = "choose"
        self.show(
            self.undo if self.history else None,
            catalog=True,
            prompt="Find a tool",
            context=selection(self.files) if self.files else "",
        )
        seen = {}
        for key in search("", self.files):
            data = CAT[key]
            title = data["name"].lower()
            if title in seen:
                seen[title]["terms"] += " " + key
                continue
            seen[title] = self.row(
                data["name"], partial(self.select, key), label(data["group"]), "", key
            )

    def enable_extra(self, key):
        portable.enable()
        self.select(key)

    def select(self, key):
        edition = os.environ.get("TOOLBOX_EDITION")
        if edition in ("core", "wheels") and key in portable.DESKTOP:
            self.show(
                self.previous(),
                title=CAT[key]["name"],
                body="This tool needs the optional desktop integration. See the installation guide.",
            )
            self.row("Back to tools", self.tools)
            return
        if edition == "core" and not portable.offline(key, ACTIONS[key]):
            self.show(
                self.previous(),
                title=CAT[key]["name"],
                body="This tool needs extra Python libraries. Download the locked packages from PyPI once and keep them in your cache. Your files stay local.",
            )
            self.row(
                "Download and continue",
                partial(self.enable_extra, key),
            )
            self.row("Back to tools", self.tools)
            return
        self.key = key
        self.item = ACTIONS[key]
        self.text, self.options = self.drafts.get(
            key, (self.seed if self.item.kind == "text" else "", self.item.defaults())
        )
        self.picked = False
        self.outputs = []
        self.result = ""
        self.needs_files = self.item.kind in (
            "file",
            "image",
            "audio",
            "video",
            "pdf",
        ) or (
            self.item.kind == "secret"
            and (key.startswith("pdf-") or key.endswith("-file"))
        )
        self.needs_text = bool(self.item.example) or key in (
            "encrypt-text",
            "decrypt-text",
        )
        if self.needs_files and not self.files:
            self.pick()
        elif self.needs_text and not (self.files and self.item.kind == "text"):
            self.input()
        else:
            self.ready()

    def ready(self):
        if self.key in ("image-resize", "resize-image"):
            self.field("width", quick=True)
        elif (
            self.key in ("image-convert", "image-converter")
            and "format" in self.options
        ):
            self.field("format", quick=True)
        elif self.item.kind == "network" or self.item.fn.__name__ == "capture":
            self.settings()
        elif self.item.kind == "generate" and self.item.fn.__name__ == "tokens":
            self.run()
        elif self.options and set(self.options) != {"quality"}:
            if self.options.keys() <= PRIVATE and len(self.options) == 1:
                self.field(next(iter(self.options)), quick=True)
            else:
                self.settings()
        else:
            self.run()

    def input(self):
        secret = self.key == "password-strength"
        prompt = (
            "Enter password"
            if secret
            else {
                "http-client": "Enter URL",
                "redirect-chain-tracer": "Enter URL",
                "ip-location": "Enter IP address",
            }.get(self.key, "Type or paste text")
        )
        self.show(
            self.previous(),
            mode="password" if secret else "text",
            prompt=prompt,
            value="" if secret else self.text,
            example="" if self.item.kind == "secret" else self.item.example[:85],
        )
        self.handlers["submit"] = self.enter
        if self.item.kind == "text":
            self.row("Choose files", self.pick, "Ctrl+O", "", shortcut="browse")

    def enter(self, value):
        if not value:
            raise ValueError("Enter a value")
        self.text = value
        if self.item.kind == "text":
            self.files = []
        self.ready()

    def preview(self, path):
        try:
            stamp = (path, path.stat().st_mtime_ns)
            if stamp not in self.previews:
                destination = self.tmp / f"preview-{len(self.previews)}.png"
                self.previews[stamp] = thumbnail(path, destination)
            self.page.update(self.previews[stamp])
        except Exception:  # noqa: BLE001, optional preview, keep the operation usable
            return

    def settings(self):
        caption = selection(self.files) if self.needs_files else ""
        self.show(
            self.input if self.needs_text and not self.files else self.previous(),
            context=caption,
            prompt="Find a setting",
        )
        action = "Apply"
        if self.item.fn.__name__ == "timer":
            action = "Start"
        if self.item.fn.__name__ == "capture":
            self.page["capture"] = self.key == "screen-recorder"
            action = "Take photo" if self.key == "webcam-photo" else "Start recording"
        if self.item.kind == "network":
            action = "Send request"
            self.page["body"] = self.text or "Look up my public IP with ipify"
        if self.item.kind == "image" and self.files:
            self.preview(self.files[0])
            action = "Preview"
            if self.page.get("pixels") and (
                "region" in self.options or "crop" in self.options
            ):
                self.page["crop"] = True
                coords = self.options.get("region") or self.options.get("crop", "")
                parts = coords.replace(",", " ").split()
                if len(parts) == 4 and all(
                    x.isdecimal() and len(x) <= 5 for x in parts
                ):
                    self.page["selection"] = list(map(int, parts))
                self.handlers["region"] = self.region
        if self.key == "pdf-redact":
            self.page["body"] = "Only selectable text is removed. Check the saved copy."
        self.row(action, self.run, "Ctrl+Enter", "", shortcut="run")
        for name, value in self.options.items():
            if name == "new_password" and self.key == "pdf-unlock":
                continue
            detail = ("••••" if value else "Enter") if name in PRIVATE else value
            self.row(
                label(name),
                partial(self.field, name),
                detail or ("Auto" if name == "height" else "Set"),
            )
        if self.needs_text:
            self.row("Edit input", self.input, icon="")
        if self.needs_files or self.item.kind == "text":
            self.row("Choose files", self.pick, "Ctrl+O", "", shortcut="browse")

    def region(self, value):
        self.options["region" if "region" in self.options else "crop"] = value
        self.settings()

    def field(self, name, quick=False):
        schema = self.item.options[name]
        change = partial(self.change, name, quick)
        back = self.settings
        if quick:
            back = (
                self.input
                if self.needs_text
                else self.pick
                if self.picked
                else self.previous()
            )
        if isinstance(schema, tuple):
            self.show(back, prompt=f"Choose {label(name).lower()}")
            for option in schema:
                title = option.upper() if name == "format" else label(option)
                self.row(
                    title,
                    partial(change, option),
                    "Current" if option == self.options[name] else "",
                )
            if quick:
                self.row("More settings", self.settings, icon="")
        else:
            secret = name in PRIVATE
            self.show(
                back,
                mode="password" if secret else "edit",
                prompt={
                    "width": "Width in pixels",
                    "height": "Height in pixels",
                    "region": "X Y width height",
                    "crop": "X Y width height",
                }.get(name, label(name)),
                value="" if secret else self.options[name],
            )
            self.page["context"] = self.page["title"]
            self.page["title"] = self.page["prompt"]
            self.handlers["submit"] = change
            if quick and name == "width":
                self.preview(self.files[0])
                self.page["context"] = "Keep proportions"
                self.page["quickWidth"] = True
                self.row("More settings", self.settings, icon="")

    def change(self, name, quick, value):
        if len(value) > 8192:
            raise ValueError("Use up to 8192 characters")
        self.options[name] = value
        if quick:
            self.run()
        else:
            self.settings()

    def pick(self):
        self.chosen = []
        self.browse(None, False)

    def browse(self, folder, saving):
        if folder is not None and not folder.is_dir():
            raise ValueError("Choose an existing folder")

        def go(path):
            self.browse(path, saving)

        if folder:
            back = partial(
                go, None if folder in (Path.home(), folder.parent) else folder.parent
            )
            entries = list(
                islice(
                    (x for x in folder.iterdir() if not x.name.startswith(".")), 4097
                )
            )
            if len(entries) > 4096:
                entries = entries[:4096]
                notice = "Showing 4096 items. Paste a full path to open any other file."
            else:
                notice = ""
            entries.sort(key=lambda x: (not x.is_dir(), x.name.casefold()))
        else:
            if saving:
                back = partial(self.result_page, self.index)
            elif self.needs_text:
                back = self.input
            else:
                back = (
                    self.settings if self.files and not self.picked else self.previous()
                )
            entries = [
                p
                for p in (
                    Path.home() / name
                    for name in (
                        "Downloads",
                        "Pictures",
                        "Documents",
                        "Videos",
                        "Music",
                        "",
                    )
                )
                if p.is_dir()
            ]
            notice = ""
            if not saving and self.key in (
                "pdf-merge",
                "merge-pdf",
                "image-combine",
                "images-to-pdf",
                "text-diff",
            ):
                notice = "Use Tab to select files in order, then press Enter."
        self.show(
            back,
            context=str(folder or ""),
            prompt="Search or paste a path",
            browser=True,
            body=notice,
        )
        self.handlers["path"] = partial(self.path, saving)
        if folder and saving:
            self.row("Save here", partial(self.save, folder), folder.name, "")
        if not saving:
            if self.chosen:
                self.row(
                    "Use selected files", self.accept_files, selection(self.chosen), ""
                )
            if self.item.kind == "image" and folder is None:
                self.row("Paste image", self.paste, "Clipboard", "")
            if folder and self.key == "folder-inspector":
                self.row(
                    "Use this folder", partial(self.use, [folder]), folder.name, ""
                )
        if folder:
            self.row("Places", partial(go, None), icon="")
        for path in entries:
            title = path.name if path != Path.home() else "Home"
            if path.is_dir():
                self.row(title, partial(go, path), icon="")
            elif not saving and path.is_file():
                row = self.row(
                    title,
                    partial(self.accept_files, path),
                    "Selected" if path in self.chosen else "",
                    "" if path in self.chosen else "",
                )
                row["toggle"] = "toggle" + row["id"]
                self.handlers[row["toggle"]] = partial(self.toggle, path)

    def path(self, saving, value):
        path = Path(value).expanduser()
        if not path.is_absolute():
            raise ValueError("Paste a full path")
        if path.is_dir():
            self.browse(path, saving)
        elif not saving and path.is_file():
            self.accept_files(path)
        else:
            raise ValueError("Check the path and try again")

    def toggle(self, path):
        if path in self.chosen:
            self.chosen.remove(path)
        elif len(self.chosen) < 128:
            self.chosen.append(path)
        else:
            raise ValueError("Choose up to 128 files")
        self.browse(path.parent, False)
        self.page["focus"] = path.name

    def accept_files(self, path=None):
        files = list(self.chosen)
        if path and path not in files:
            files.append(path)
        self.use(files)

    def use(self, files):
        if not 1 <= len(files) <= 128:
            raise ValueError("Choose 1 to 128 files")
        self.files = files
        self.picked = True
        self.text = ""
        self.ready()

    def paste(self):
        with tempfile.NamedTemporaryFile(
            dir=self.tmp, suffix=".png", delete=False
        ) as f:
            paste = subprocess.run(
                ["wl-paste", "--no-newline", "--type", "image/png"],
                stdout=f,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
        if paste.returncode:
            raise ValueError("Copy an image first")
        self.use([Path(f.name)])

    def run(self):
        if self.needs_files and not self.files:
            self.pick()
            return
        if self.item.fn.__name__ == "timer":
            seconds = self.item.fn(self.key, "", [], self.options, None)
            self.show(
                self.settings, mode="timer", seconds=seconds, up=self.key == "stopwatch"
            )
            return
        out = Path(tempfile.mkdtemp(dir=self.tmp))
        try:
            self.result = worker(self.key, self.text, self.files, self.options, out)
        except ValueError:
            if not self.page or self.page.get("title") == "Toolbox":
                self.settings()
            raise
        self.outputs = sorted(out.iterdir())
        self.index = 0
        if not self.history:
            self.origin = next(
                (p.parent for p in self.files if self.tmp not in p.parents), None
            )
        self.result_page()

    def result_page(self, index=0):
        self.index = index
        adjust = (
            self.settings
            if self.options or self.needs_files
            else self.input
            if self.needs_text
            else self.previous()
        )
        self.show(
            adjust,
            body=self.result[:4096] + ("…" if len(self.result) > 4096 else ""),
            prompt="Find an action",
        )
        if self.key in ("markdown-preview", "markdown-editor", "markdown-viewer"):
            self.page["styled"] = True
            self.page["body"] = markdown_preview(self.result)
        if self.outputs:
            current = self.outputs[index]
            self.page["context"] = current.name
            self.preview(current)
            if self.key in BROWSER:
                self.page["body"] = (
                    "Open only trusted content. Scripts can run in your browser."
                )
                self.row(
                    "Save and open in browser",
                    self.open_browser,
                    self.destination().name,
                    "",
                )
            self.row(
                "Save a copy"
                if len(self.outputs) == 1
                else f"Save {len(self.outputs)} files",
                self.save,
                self.destination().name,
                "",
                shortcut="save",
            )
            if len(self.outputs) > 1:
                self.row(
                    "Next file",
                    partial(self.result_page, (index + 1) % len(self.outputs)),
                    f"{index + 1} / {len(self.outputs)}",
                    "",
                )
                self.row(
                    "Previous file",
                    partial(self.result_page, (index - 1) % len(self.outputs)),
                    icon="",
                )
        if self.result or self.page.get("pixels"):
            self.row(
                "Copy result" if self.result else "Copy image",
                self.copy,
                "Ctrl+C",
                "",
                shortcut="copy",
            )
        if self.outputs or self.result:
            if not self.outputs:
                self.handlers["save"] = self.save
                self.page["save"] = True
            self.row("Save to folder…", partial(self.browse, None, True), icon="")
            if self.item.kind != "secret" and len(self.result.encode()) <= MAX_TEXT:
                self.row("Use in another tool", self.chain, icon="")
        else:
            self.page["body"] = "No results"
        if self.item.kind == "generate":
            self.row("Generate again", self.run, icon="")
        if self.options or self.needs_files or self.needs_text:
            self.row(
                "Adjust settings" if self.options else "Change input", adjust, icon=""
            )
        if self.history:
            self.row("Undo last step", self.undo, icon="")
        self.row("Done", self.done, "", "")

    def done(self, message=""):
        self.page = {"close": True, "message": message}

    def destination(self):
        if self.origin and os.access(self.origin, os.W_OK):
            return self.origin
        folder = Path.home() / "Downloads"
        return folder if folder.is_dir() else Path.home()

    def save(self, folder=None):
        dest = folder or self.destination()
        saved = [publish(p, dest) for p in self.outputs]
        if self.result:
            text = Path(tempfile.mkdtemp(dir=self.tmp)) / "result.txt"
            text.write_text(self.result)
            saved.append(publish(text, dest))
        self.done(
            saved[0] if len(saved) == 1 else f"Saved {len(saved)} files in {dest}"
        )

    def copy(self):
        if self.result:
            data = self.result.encode()
            fmt = "text/plain;charset=utf-8"
        else:
            import io

            from .images import load_image

            buf = io.BytesIO()
            load_image(self.outputs[self.index]).convert("RGBA").save(buf, "PNG")
            data = buf.getvalue()
            fmt = "image/png"
        subprocess.run(
            ["wl-copy", "--type", fmt],
            input=data,
            timeout=10,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.done("Copied")

    def open_browser(self):
        page = self.outputs[self.index]
        if page.suffix.lower() != ".html":
            raise ValueError("Select an HTML file")
        saved = Path(publish(page, self.destination()))
        subprocess.run(
            ["xdg-open", saved.as_uri()],
            timeout=15,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        self.done(str(saved))

    def chain(self):
        if len(self.history) >= 32:
            raise ValueError("Save a copy before starting another edit")
        fields = (
            "key",
            "item",
            "options",
            "files",
            "text",
            "needs_files",
            "needs_text",
            "result",
            "outputs",
            "index",
            "drafts",
            "direct",
            "seed",
            "picked",
        )
        self.history.append({k: getattr(self, k) for k in fields})
        self.files = self.outputs
        self.seed = self.result if not self.outputs else ""
        self.drafts = {}
        self.key = "choose"
        self.tools()

    def undo(self):
        self.__dict__.update(self.history.pop())
        self.result_page(self.index)


def stop(*_):
    raise SystemExit


def serve():
    signal.signal(signal.SIGTERM, stop)
    with tempfile.TemporaryDirectory(prefix="toolbox-menu-") as tmp:
        session = Menu(tmp)
        for _ in range(4096):
            line = sys.stdin.buffer.readline(6 * MAX_TEXT + 4096)
            if not line or not line.endswith(b"\n"):
                break
            event = json.loads(line)
            page = session.handle(event)
            print(json.dumps(page, ensure_ascii=True), flush=True)
            if page.get("close"):
                break
