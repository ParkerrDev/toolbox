"""One action registry for the desktop, CLI, tests and MCP."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = json.loads((ROOT / "catalog.json").read_text())
ACTIONS = {}
MAX_TEXT = 2**20


@dataclass
class Action:
    fn: object
    example: str
    kind: str
    options: dict

    def defaults(self):
        return {k: v[0] if isinstance(v, tuple) else v for k, v in self.options.items()}


def tool(ids, example="", kind="text", **options):
    def register(f):
        for key in ids.split():
            if key in ACTIONS or key not in CAT:
                raise ValueError(key)
            ACTIONS[key] = Action(f, example, kind, options)
        return f

    return register


def bounded(value, a=1, b=10000):
    n = int(value)
    if not a <= n <= b:
        raise ValueError(f"Enter a value from {a} to {b}")
    return n


def need(paths, n=1):
    if len(paths) < n:
        raise ValueError(f"Select at least {n} file(s)")
    return paths[0]


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, default=str, allow_nan=False)


def command(*args, stdin=None):
    r = subprocess.run(args, input=stdin, capture_output=True, timeout=90, check=False)
    if r.returncode:
        raise ValueError(r.stderr.decode(errors="replace")[:480] or "Command failed")
    return r.stdout


def load():
    from . import (  # noqa: F401
        data,
        dates,
        design,
        documents,
        files,
        images,
        mathkit,
        media,
        security,
        web,
        words,
    )


def dispatch(key, text, files, opts, out):
    item = ACTIONS[key]
    if len(files) > 128 or len(text.encode()) > MAX_TEXT:
        raise ValueError("Limit is 128 files and 1 MiB of text")
    if opts.keys() - item.options.keys():
        raise ValueError("Unknown option")
    values = item.defaults()
    for k, v in opts.items():
        schema = item.options[k]
        if isinstance(schema, tuple) and v not in schema:
            raise ValueError(f"{k} must be one of {schema}")
        if not isinstance(v, (str, int, float)) or len(str(v)) > 8192:
            raise ValueError("Invalid value")
        values[k] = str(v)
    paths = [Path(p).resolve(strict=True) for p in files]
    if any(not (p.is_file() or p.is_dir()) for p in paths):
        raise ValueError("Local files only")
    if (
        item.kind == "text"
        and paths
        and (not text or key.endswith("diff") or key == "diff-checker")
    ):
        if sum(p.stat().st_size for p in paths) > MAX_TEXT:
            raise ValueError("Text files up to 1 MiB")
        text = "\n".join(p.read_text() for p in paths)
    result = item.fn(key, text, paths, values, Path(out))
    if result is None:
        return ""
    return result if isinstance(result, str) else dump(result)


def search(query, paths=()):
    words = re.findall(r"\w+", query.lower().replace("-", " "))
    import mimetypes

    kinds = set()
    for path in paths[:8]:
        mime = mimetypes.guess_type(str(path))[0] or ""
        kinds.add("pdf" if mime == "application/pdf" else mime.split("/")[0])
        if str(path).endswith(
            (".json", ".csv", ".txt", ".md", ".yaml", ".html", ".xml", ".ics")
        ):
            kinds.add("text")
    preferred = (
        "photo-editor"
        if "image" in kinds
        else "pdf-viewer"
        if "pdf" in kinds
        else "video-inspector"
        if "video" in kinds
        else "audio-inspector"
        if "audio" in kinds
        else "file-inspector"
        if paths
        else "photo-editor"
    )
    if paths and Path(paths[0]).is_dir():
        preferred = "folder-inspector"

    def rank(key):
        x = CAT[key]
        return (
            key != query,
            key != preferred,
            ACTIONS[key].kind not in kinds,
            ACTIONS[key].kind != "file" if paths else False,
            not x["name"].lower().startswith(query.lower()),
            x["name"].lower(),
        )

    return sorted(
        (
            k
            for k in ACTIONS
            if all(
                w in (k + " " + CAT[k]["name"] + " " + CAT[k]["group"]).lower()
                for w in words
            )
        ),
        key=rank,
    )


def publish(source, dest):
    """Create a fresh copy even if another process saves at the same instant."""
    if not dest.is_dir():
        raise ValueError("Choose an existing output folder")
    for i in range(1000):
        target = dest / (
            source.name if not i else f"{source.stem} ({i}){source.suffix}"
        )
        try:
            with source.open("rb") as src, target.open("xb") as dst:
                try:
                    shutil.copyfileobj(src, dst)
                except BaseException:
                    target.unlink(missing_ok=True)
                    raise
            return str(target)
        except FileExistsError:
            continue
    raise FileExistsError("Choose another folder")


def worker(key, text, files, options, tmp):
    job = json.dumps([key, text, list(map(str, files)), options or {}, str(tmp)])
    with subprocess.Popen(
        [
            sys.executable,
            "-I",
            "-B",
            *(["-S"] if sys.flags.no_site else []),
            ROOT / "launch.py",
            "worker",
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as proc:
        try:
            result, err = proc.communicate(job, timeout=110)
        except BaseException as exc:
            # The menu can close mid-job. Stop codecs and recorder children too.
            import signal
            from contextlib import suppress

            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            if isinstance(exc, subprocess.TimeoutExpired):
                raise ValueError("Operation timed out") from None  # noqa: TRY004, timeout is an operational error
            raise
        if proc.returncode:
            raise ValueError(err[-500:] or "Operation failed")
        return result


def run(key, text="", files=(), options=None, output=None, limit=2048):
    if key not in ACTIONS:
        raise ValueError("Unknown tool")
    if ACTIONS[key].kind in ("interactive", "network", "secret"):
        raise ValueError("Desktop only")
    if any(not Path(p).is_absolute() for p in files):
        raise ValueError("Use absolute input paths")
    if output and (not Path(output).is_absolute() or not Path(output).is_dir()):
        raise ValueError("Use an absolute output folder")
    if len(text.encode()) > MAX_TEXT or len(files) > 128:
        raise ValueError("Limit is 128 files and 1 MiB of text")
    with tempfile.TemporaryDirectory(prefix="toolbox-") as tmp:
        result = worker(key, text, files, options, tmp)
        items = sorted(Path(tmp).iterdir())
        if items and not output:
            raise ValueError("Pass output as an existing directory to save files")
        if output and result:
            entry = Path(tmp) / "result.txt"
            with entry.open("x") as stream:
                stream.write(result)
            items.append(entry)
        return {
            "text": result[:limit],
            "truncated": len(result) > limit,
            "files": [publish(x, Path(output)) for x in items],
        }


def summon(key, files):
    """Pass only the action and selection to an on-demand Omarchy overlay."""
    data = json.dumps({"key": key, "files": files}, ensure_ascii=False)
    if len(data.encode()) > 96000:
        raise ValueError("Select fewer files")
    response = command(
        "omarchy-shell", "shell", "summon", "io.github.parkerrdev.toolbox", data
    )
    if response.strip() != b"ok":
        raise RuntimeError("Enable the Toolbox shell plugin first")


def main():
    os.environ.setdefault(
        "TIKTOKEN_CACHE_DIR", str(Path.home() / ".cache" / "omarchy-toolbox" / "tokens")
    )
    os.umask(0o077)
    if sys.flags.no_site:
        from . import portable

        portable.restore()
    args = sys.argv[1:]
    if args and args[0] not in ("worker", "mcp", "run", "search", "flow"):
        try:
            summon(args[0], args[1:])
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as e:
            sys.exit(str(e))
        return
    load()
    match args:
        case ["worker"]:
            import resource

            resource.setrlimit(resource.RLIMIT_FSIZE, (2**30, 2**30))
            resource.setrlimit(resource.RLIMIT_CPU, (100, 105))
            resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
            os.environ["OPENBLAS_NUM_THREADS"] = "1"
            try:
                result = dispatch(*json.load(sys.stdin))
                if len(result) > 8 * MAX_TEXT:
                    raise ValueError("Text result exceeds 8 MiB")
                sys.stdout.write(result)
            except Exception as e:  # noqa: BLE001, return codec errors across the worker boundary
                sys.exit(str(e)[:500] or type(e).__name__)
        case ["mcp"]:
            from .server import server

            server.run(transport="stdio")
        case ["run"]:
            print(dump(run(**json.load(sys.stdin))))
        case ["search", *terms]:
            print("\n".join(search(" ".join(terms))[:12]))
        case ["flow"]:
            from .menu import serve

            serve()
