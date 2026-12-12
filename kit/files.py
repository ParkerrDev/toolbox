import hashlib
import itertools
import os
import shutil
import stat
import zipfile
from pathlib import Path

from . import command, need, tool


@tool(
    "file-inspector file-type-detector file-size-analyzer file-compare duplicate-files hex-viewer folder-inspector zip-tool zip-create zip-browser zip-extractor",
    kind="file",
)
@tool("batch-rename", kind="file", prefix="Photo")
def files(k, t, p, o, d):
    f = need(p)
    if k == "folder-inspector":
        with os.scandir(f) as entries:
            return {
                x.name: x.stat(follow_symlinks=False).st_size
                for x in itertools.islice(entries, 1024)
            }
    if k == "batch-rename":
        if Path(o["prefix"]).name != o["prefix"]:
            raise ValueError("Enter a filename prefix")
        for i, a in enumerate(p, 1):
            shutil.copyfile(a, d / f"{o['prefix']}-{i:03}{a.suffix}")
        return
    if k in ("zip-create", "zip-tool") and not (
        k == "zip-tool" and zipfile.is_zipfile(f)
    ):
        with zipfile.ZipFile(d / "archive.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for a in p:
                if a.name in z.namelist():
                    raise ValueError("Duplicate filename")
                z.write(a, a.name)
        return
    if k.startswith("zip"):
        with zipfile.ZipFile(f) as z:
            if k == "zip-browser":
                return {a.filename: a.file_size for a in z.infolist()}
            if (
                len(z.infolist()) > 128
                or sum(i.file_size for i in z.infolist()) > 512 * 1024**2
            ):
                raise ValueError("Archive exceeds 128 entries or 512 MiB")
            for info in z.infolist():
                path = Path(info.filename)
                if (
                    path.is_absolute()
                    or ".." in path.parts
                    or stat.S_ISLNK(info.external_attr >> 16)
                ):
                    raise ValueError("Unsafe archive entry")
                if not info.is_dir():
                    with z.open(info) as src, (d / path.name).open("xb") as dst:
                        shutil.copyfileobj(src, dst)
        return
    if k == "hex-viewer":
        with f.open("rb") as stream:
            data = stream.read(65536)
        return "\n".join(
            f"{i:08x}  " + data[i : i + 16].hex(" ") for i in range(0, len(data), 16)
        )
    if k in ("file-compare", "duplicate-files"):
        need(p, 2)
        by = {}
        for a in p:
            with a.open("rb") as src:
                by.setdefault(
                    hashlib.file_digest(src, "sha256").hexdigest(), []
                ).append(a.name)
        return {
            "identical": len(by) == 1,
            "duplicates": [x for x in by.values() if len(x) > 1],
        }
    return {
        str(a): {
            "bytes": a.stat().st_size,
            "type": command("file", "-b", "--mime-type", "--", a).decode().strip(),
            "details": command("file", "-b", "--", a).decode().strip(),
        }
        for a in p
    }


@tool("vcard vcard-qr", kind="generate", name="Alex", phone="", email="")
@tool("wifi-qr", kind="secret", ssid="", password="")
@tool("qr-generator qr-code-generator", "https://example.org")
@tool("batch-qr-code-generator", "One\nTwo")
@tool("qr-scanner", kind="image")
def qr(k, t, p, o, d):
    import qrcode
    import zxingcpp
    from PIL import Image

    if k == "qr-scanner":
        return [x.text for x in zxingcpp.read_barcodes(Image.open(need(p)))]
    if k.startswith("vcard"):
        t = "BEGIN:VCARD\r\nVERSION:3.0\r\nFN:{name}\r\nTEL:{phone}\r\nEMAIL:{email}\r\nEND:VCARD".format(
            **o
        )
        if k == "vcard":
            return t
    if k == "wifi-qr":
        import re

        t = "WIFI:T:WPA;S:{ssid};P:{password};;".format(
            **{a: re.sub(r'([\\;,:"])', r"\\\1", b) for a, b in o.items()}
        )
    rows = t.splitlines() if k.startswith("batch") else [t]
    if len(rows) > 128:
        raise ValueError("Limit is 128 codes")
    for i, x in enumerate(rows):
        qrcode.make(x).save(d / f"qr-{i + 1}.png")


@tool("barcode-generator ean-barcode upc-barcode", "123456789012")
def barcode(k, t, p, o, d):
    import barcode

    name = {"ean-barcode": "ean13", "upc-barcode": "upca"}.get(k, "code128")
    barcode.get(name, t).save(str(d / "barcode"))
