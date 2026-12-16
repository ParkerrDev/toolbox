"""Start with offline tools. Only a deliberate download enables optional wheels."""

import hashlib
import os
import subprocess
import sys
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
    return cache / "omarchy-toolbox" / f"{sys.implementation.cache_tag}-{lock}"


def cached():
    folder = location()
    python = folder / "bin/python"
    if (
        (folder / ".ready").is_file()
        and python.is_file()
        and os.access(python, os.X_OK)
    ):
        return python
    return None


def download():
    folder = location()
    if not folder.is_absolute() or folder.is_symlink():
        raise ValueError("Choose a private, absolute cache directory")
    # Source-only packages belong to the full developer installation.
    args = [
        "uv",
        "sync",
        "--no-config",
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
            timeout=240,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(folder)},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Check your connection and uv, then retry the download."
        ) from exc
    (folder / ".ready").touch()
    return folder / "bin/python"


def enable():
    global worker_python
    python = download()
    packages = (
        python.parents[1]
        / "lib"
        / f"python{sys.version_info.major}.{sys.version_info.minor}"
        / "site-packages"
    )
    if not packages.is_dir():
        raise ValueError("The downloaded libraries are unavailable")
    sys.path.append(str(packages))
    worker_python = str(python)
    os.environ["TOOLBOX_EDITION"] = "wheels"


worker_python = None
