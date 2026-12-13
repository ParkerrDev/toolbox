"""Install only owned files. Refuse to replace user modifications."""

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import json5

import kit

ID = "io.github.parkerrdev.toolbox"
BEGIN = "  // omarchy-toolbox begin "
END = "  // omarchy-toolbox end\n"
GROUPS = {
    "images": "Images",
    "pdf": "PDF",
    "developer": "Developer",
    "files": "Files",
    "calendar": "Calendar",
    "business": "Business",
    "media": "Audio and Video",
    "utilities": "Calculators and Utilities",
    "security": "Privacy",
    "data": "Data",
    "social": "Social",
    "text": "Text",
    "design": "Design",
    "web": "Web",
    "units": "Unit Presets",
    "generators": "Generators",
    "finance": "Finance",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def menu():
    entries = {
        "toolbox": {"label": "Toolbox", "icon": "󰦬"},
        "toolbox.choose": {"label": "Find a Tool…", "action": "omarchy-toolbox choose"},
    }
    labels = {}
    for k, x in kit.CAT.items():
        if not re.fullmatch(r"[a-z0-9-]+", k):
            raise ValueError("Unsafe tool ID")
        label = x["name"].lower()
        if label in labels:
            entries[labels[label]]["searchTerms"].append(k)
            continue
        group = x["group"]
        parent = "toolbox." + group
        entries.setdefault(parent, {"label": GROUPS[group]})
        key = parent + "." + k
        labels[label] = key
        entries[key] = {
            "label": x["name"],
            "action": "omarchy-toolbox " + k,
            "searchTerms": [k, group, "toolbox"],
        }
    for row in entries.values():
        if "searchTerms" in row:
            row["description"] = " ".join(
                word.replace("-", " ") for word in row["searchTerms"]
            )
    return entries


def updated(raw, remove=False):
    """Insert just inside the object. Preserve the original text byte for byte."""
    if BEGIN in raw:
        start = raw.index(BEGIN)
        stamp, tail = raw[start + len(BEGIN) :].split("\n", 1)
        body, end = tail.split(END, 1)
        if digest(body.encode()) != stamp:
            raise ValueError(
                "The managed Toolbox rows were edited. Preserve or move your changes first."
            )
        raw = raw[: start - 1] + end
    if remove:
        return raw
    obj = json5.loads(raw)
    if not isinstance(obj, dict):
        raise TypeError("Expected a JSONC menu object")
    wrapped = isinstance(obj.get("items"), dict)
    if any(
        k == "toolbox" or k.startswith("toolbox.")
        for k in (obj["items"] if wrapped else obj)
    ):
        raise ValueError("A different Toolbox menu already exists")
    clean = re.sub(r"(?m)^\s*//[^\n]*", lambda m: " " * len(m[0]), raw)
    match = re.search(r'"items"\s*:\s*\{' if wrapped else r"\{", clean)
    if not match:
        raise ValueError("Cannot locate menu root")
    pos = match.end()
    rows = menu()
    body = "".join(
        "  "
        + json.dumps(k)
        + ": "
        + json.dumps(x, ensure_ascii=False, separators=(",", ":"))
        + ",\n"
        for k, x in rows.items()
    )
    result = (
        raw[:pos] + "\n" + BEGIN + digest(body.encode()) + "\n" + body + END + raw[pos:]
    )
    parsed = json.loads(
        re.sub(r",(\s*[}\]])", r"\1", re.sub(r"(?m)^\s*//[^\n]*", "", result))
    )
    data = parsed["items"] if wrapped else parsed
    if not all(data.get(k) == v for k, v in rows.items()):
        raise ValueError("Could not verify merged menu")
    return result


def write(path, data, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    tmp.chmod(mode)
    tmp.replace(path)


class Journal:
    """Remember each path before it changes so a failed setup restores all of them."""

    def __init__(self):
        self.saved = {}

    def keep(self, path):
        if path in self.saved:
            return
        if path.is_symlink():
            self.saved[path] = ("link", os.readlink(path))
        elif path.exists():
            self.saved[path] = (
                "file",
                path.read_bytes(),
                stat.S_IMODE(path.stat().st_mode),
            )
        else:
            self.saved[path] = ("none",)

    def write(self, path, data, mode=0o644):
        self.keep(path)
        write(path, data, mode)

    def unlink(self, path):
        self.keep(path)
        path.unlink(missing_ok=True)

    def symlink(self, path, target):
        self.keep(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)

    def undo(self):
        for path, old in reversed(list(self.saved.items())):
            if path.is_symlink() or path.exists():
                path.unlink()
            if old[0] == "link":
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(old[1])
            elif old[0] == "file":
                write(path, old[1], old[2])


def shell_plugins():
    result = subprocess.run(
        ["omarchy-shell", "shell", "listPlugins"],
        check=True,
        capture_output=True,
        text=True,
    )
    return {row["id"]: row for row in json.loads(result.stdout)}


def refresh_menu(remove):
    subprocess.run(
        ["omarchy-shell", "shell", "rescanPlugins"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    if not remove:
        plugin = shell_plugins().get(ID, {})
        if plugin.get("kinds") != ["overlay"]:
            raise RuntimeError("Omarchy has not registered the Toolbox overlay")
        if not plugin["enabled"]:
            subprocess.run(["omarchy", "plugin", "enable", ID], check=True)
        if not shell_plugins()[ID]["enabled"]:
            raise RuntimeError("Could not enable the Toolbox menu")


def change(home, runtime, remove=False, agents=False, live=False):
    config = home / ".config/omarchy"
    data = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share")
    state = runtime / "integration.json"
    previous = json.loads(state.read_text()) if state.exists() else {}
    m = config / "extensions/omarchy-menu.jsonc"
    if m.is_symlink():
        m = m.resolve(strict=True)
    before = m.read_bytes() if m.exists() else b"{}\n"
    after = updated(before.decode(), remove).encode()
    root = config / "plugins" / ID
    paths = {
        data / "folio/plugins/omarchy-toolbox/manifest.json": kit.ROOT
        / "folio/actions.json",
    }
    # Omarchy owns a marketplace clone. Install only the companion files
    # when running in that checkout and leave its tracked files untouched.
    checkout = root.resolve() == kit.ROOT.resolve()
    if not checkout:
        paths[root / "manifest.json"] = kit.ROOT / "manifest.json"
        for file in (kit.ROOT / "plugin").rglob("*"):
            if file.is_file():
                paths[root / file.relative_to(kit.ROOT)] = file
    elif any(Path(name).is_relative_to(root) for name in previous):
        raise ValueError(
            "Remove the earlier standalone installation before using the marketplace checkout"
        )
    if agents:
        for file in (kit.ROOT / "skills").rglob("*"):
            if file.is_file():
                paths[home / ".codex" / file.relative_to(kit.ROOT)] = file
    binary = home / ".local/bin/omarchy-toolbox"
    if binary.is_symlink():
        if binary.readlink() != runtime / "omarchy-toolbox":
            raise FileExistsError(binary)
    elif binary.exists():
        raise FileExistsError(binary)
    for target in set(paths) | {Path(x) for x in previous}:
        if target.is_symlink() or (
            target.exists() and digest(target.read_bytes()) != previous.get(str(target))
        ):
            raise FileExistsError(f"Preserving modified or unrelated file {target}")
    if m.exists() and m.read_bytes() != before:
        raise ValueError("Menu changed during setup")
    was_enabled = bool(live and shell_plugins().get(ID, {}).get("enabled"))
    journal = Journal()
    try:
        apply(journal, paths, previous, binary, runtime, state, remove, was_enabled)
        if before != after:
            mode = stat.S_IMODE(m.stat().st_mode) if m.exists() else 0o644
            journal.write(m, after, mode)
        if live:
            refresh_menu(remove)
    except BaseException:
        journal.undo()
        if live:
            restore_shell(was_enabled)
        raise


def apply(journal, paths, previous, binary, runtime, state, remove, was_enabled):
    if remove:
        if was_enabled and previous:
            subprocess.run(["omarchy", "plugin", "disable", ID], check=True)
        for target in previous:
            path = Path(target)
            journal.unlink(path)
            for directory in list(path.parents)[:3]:
                if directory.name in ("plugins", "skills"):
                    break
                try:
                    directory.rmdir()
                except OSError:
                    break
        journal.unlink(binary)
        journal.unlink(state)
        return
    if not binary.is_symlink():
        journal.symlink(binary, runtime / "omarchy-toolbox")
    for target, src in paths.items():
        data = src.read_bytes()
        journal.write(target, data)
        previous[str(target)] = digest(data)
    journal.write(state, json.dumps(previous).encode(), 0o600)


def restore_shell(was_enabled):
    """Best effort: put the running shell back the way setup found it."""
    try:
        subprocess.run(
            ["omarchy-shell", "shell", "rescanPlugins"],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        enabled = shell_plugins().get(ID, {}).get("enabled")
        if was_enabled and not enabled:
            subprocess.run(["omarchy", "plugin", "enable", ID], check=True)
        elif enabled and not was_enabled:
            subprocess.run(["omarchy", "plugin", "disable", ID], check=True)
    except (OSError, subprocess.CalledProcessError, ValueError):
        print("Could not refresh Omarchy's plugins after rollback", file=sys.stderr)


if __name__ == "__main__":
    change(
        Path.home(),
        Path(sys.argv[1]),
        "--remove" in sys.argv,
        "--agents" in sys.argv,
        "--live" in sys.argv,
    )
