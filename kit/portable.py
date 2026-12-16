"""Start with offline tools. Only a deliberate download enables optional wheels."""

import hashlib
import os
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from . import ROOT

# Checked with every example in an isolated, site-package-free interpreter.
CORE = {
    "data": {"js", "data", "mock", "stats"},
    "dates": {"timer"},
    "design": {"typography"},
    "mathkit": {"compute", "weighted", "calc", "scientific", "paper"},
    "security": {"encode", "base", "hashes", "pick"},
    "web": {"links", "client", "addresses", "playground", "browser"},
    "words": {"lines", "counts", "change", "diff", "fancy", "generate"},
}
EXTRA = {
    "json-path",
    "json-validator",
    "json-schema",
    "json-schema-generator",
    "json-to-xml",
    "json-to-yaml",
    "csv-chart",
    "roman-numerals",
    "number-to-words",
    "amount-in-words",
}
DESKTOP = {"svg-optimizer", "svg-tools", "css-minifier"}


def offline(key, item):
    module = item.fn.__module__.split(".")[-1]
    return key not in EXTRA and item.fn.__name__ in CORE.get(module, set())


def location():
    lock = hashlib.sha256((ROOT / "uv.lock").read_bytes()).hexdigest()[:20]
    cache = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "omarchy-toolbox" / f"wheels-{sys.implementation.cache_tag}-{lock}"


def private_path(folder, create=False):
    """Only descend through real directories controlled by root or this user."""
    if not folder.is_absolute() or ".." in folder.parts:
        return False
    uid = os.getuid()
    for path in [*reversed(folder.parents), folder]:
        if create and path != path.parent:
            path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid not in {0, uid}
            or info.st_mode & 0o022
        ):
            return False
    return info.st_uid == uid


def cached():
    folder = location()
    try:
        if not private_path(folder) or folder.lstat().st_mode & 0o077:
            return None
        # A package directory is published atomically. Never launch a cached
        # interpreter or evaluate the site's .pth startup files.
        packages = folder / "packages"
        if not private_path(packages) or packages.lstat().st_mode & 0o077:
            return None
        return packages
    except OSError:
        return None


def download():
    folder = location()
    try:
        if not private_path(folder, create=True) or folder.lstat().st_mode & 0o077:
            raise ValueError("Choose a private cache without shared or linked folders.")
        if packages := cached():
            return packages
        if (folder / "packages").is_symlink() or (folder / "packages").exists():
            raise ValueError("Move the unsafe package cache aside before downloading.")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            fresh = Path(tmp) / "env"
            sync(fresh)
            libraries = (
                fresh
                / "lib"
                / f"python{sys.version_info.major}.{sys.version_info.minor}"
                / "site-packages"
            )
            libraries.chmod(0o700)
            libraries.rename(folder / "packages")
    except OSError as exc:
        raise ValueError("Choose a private, writable cache and try again.") from exc
    packages = cached()
    if not packages:
        raise ValueError("The package cache is unavailable.")
    return packages


def sync(folder):
    cache = Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache")
    wheels = Path(os.getenv("UV_CACHE_DIR") or cache / "uv")
    if not private_path(wheels, create=True):
        raise ValueError("Choose a user-owned uv cache with safe permissions.")
    # Source-only packages belong to the full developer installation.
    args = [
        "uv",
        "sync",
        "--no-config",
        "--cache-dir",
        str(wheels),
        "--link-mode=copy",
        "--project",
        str(ROOT),
        "--frozen",
        "--no-build",
        "--no-install-project",
        "--no-python-downloads",
        "--python",
        sys.executable,
    ]
    for package in ("csscompressor", "scour", "docopt"):
        args.extend(("--no-install-package", package))
    try:
        subprocess.run(
            args,
            check=True,
            timeout=900,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(folder)},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Check your connection and uv, then retry the download."
        ) from exc


def enable():
    packages = download()
    sys.path.append(str(packages))
    os.environ["TOOLBOX_EDITION"] = "wheels"


def restore():
    if os.environ.get("TOOLBOX_EDITION") not in {"wheels", "core"}:
        return
    if packages := cached():
        sys.path.append(str(packages))
        os.environ["TOOLBOX_EDITION"] = "wheels"
    else:
        os.environ["TOOLBOX_EDITION"] = "core"
