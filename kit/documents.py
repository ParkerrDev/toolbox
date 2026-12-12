"""Document operations. All writes are to a private job directory."""

import csv
import datetime
import difflib
import html
import io
import math

from . import bounded, need, tool


@tool("images-to-pdf image-to-pdf", kind="image")
def pictures(k, t, p, o, d):
    import pymupdf as pdf

    from .images import load_image

    need(p)
    with pdf.open() as doc:
        for f in p:
            im = load_image(f)
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            page = doc.new_page(width=im.width, height=im.height)
            page.insert_image(page.rect, stream=buf.getvalue())
        doc.save(d / "pictures.pdf", deflate=True)


@tool("text-to-pdf", "Example text")
@tool("markdown-to-pdf", "# Example")
@tool("html-to-pdf", "<h1>Example</h1>")
@tool("docx-to-pdf pptx-to-pdf xlsx-to-pdf", kind="file")
def convert(k, t, p, o, d):
    import pymupdf as pdf
    from bs4 import BeautifulSoup

    if k.startswith("docx"):
        from docx import Document

        doc = Document(str(need(p)))
        t = "\n".join(x.text for x in doc.paragraphs)
    if k.startswith("pptx"):
        from pptx import Presentation

        t = "\n\n".join(
            "\n".join(x.text for x in slide.shapes if x.has_text_frame)
            for slide in Presentation(str(need(p))).slides
        )
    if k.startswith("xlsx"):
        from openpyxl import load_workbook

        wb = load_workbook(need(p), read_only=True, data_only=True)
        t = "\n\n".join(
            "\n".join(" | ".join(str(x or "") for x in row) for row in sheet.values)
            for sheet in wb
        )
    if k.startswith("markdown"):
        from markdown_it import MarkdownIt

        t = MarkdownIt("commonmark", {"html": False}).render(t)
    if k.startswith(("markdown", "html")):
        soup = BeautifulSoup(t, "html.parser")
        for node in list(soup.find_all(True)):
            if node.name not in [
                "p",
                "pre",
                "code",
                "h1",
                "h2",
                "h3",
                "h4",
                "h5",
                "h6",
                "ul",
                "ol",
                "li",
                "table",
                "th",
                "tr",
                "td",
                "b",
                "strong",
                "i",
                "em",
                "br",
                "blockquote",
            ]:
                node.unwrap()
            else:
                node.attrs = {}
        content = str(soup)
    else:
        content = "<p>" + html.escape(t).replace("\n", "<br>") + "</p>"
    story = pdf.Story(html=content)
    rect = pdf.paper_rect("a4")
    with pdf.DocumentWriter(str(d / "document.pdf")) as writer:
        for _ in range(512):
            device = writer.begin_page(rect)
            more, _ = story.place(rect + (40, 40, -40, -40))
            story.draw(device)
            writer.end_page()
            if not more:
                break
        else:
            raise ValueError("Limit is 512 pages")


@tool(
    "invoice-generator receipt-generator quote-generator bill-generator expense-report packing-slip purchase-order proforma-invoice credit-note",
    "Design,3,85\nHosting,1,12",
    sender="Company",
    recipient="Customer",
    number="001",
    currency="USD",
    tax_percent="0",
)
def invoice(k, t, p, o, d):
    from decimal import Decimal

    from . import CAT

    total = Decimal(0)
    lines = [
        CAT[k]["name"].removesuffix(" Generator") + " #" + o["number"],
        str(datetime.date.today()),
        o["sender"],
        "To " + o["recipient"],
        "",
    ]
    for name, n, v in csv.reader(io.StringIO(t)):
        amt = Decimal(n) * Decimal(v)
        total += amt
        lines.append(
            f"{name}   {n} x {v}   {amt:.2f}" if k != "packing-slip" else f"{name}  {n}"
        )
    if k != "packing-slip":
        tax = total * Decimal(o["tax_percent"]) / 100
        lines += ["", f"Tax   {tax:.2f}", f"Total   {total + tax:.2f} " + o["currency"]]
    convert("text-to-pdf", "\n".join(lines), p, o, d)
    return "\n".join(lines)


def opened(path, password=""):
    import pymupdf as pdf

    doc = pdf.open(path)
    if not doc.is_pdf or doc.needs_pass and not doc.authenticate(password):
        raise ValueError("Choose a PDF and supply its password if protected")
    if not 0 < len(doc) <= 1000:
        raise ValueError("Choose a document of 1 to 1000 pages")
    return doc


def pages(s, n):
    if not s or s == "all":
        return list(range(n))
    out = []
    for part in s.split(","):
        a, sep, b = part.partition("-")
        lo = bounded(a, 1, n)
        hi = bounded(b, lo, n) if sep else lo
        out.extend(range(lo - 1, hi))
        if len(out) > 1000:
            raise ValueError("Choose at most 1000 pages")
    return out


@tool(
    "pdf-inspector pdf-size-analyzer pdf-structure pdf-page-counter pdf-page-dimensions pdf-version pdf-fonts pdf-attachments pdf-color-space pdf-word-counter pdf-to-text pdf-to-html pdf-to-markdown pdf-compare",
    kind="pdf",
)
def inspect(k, t, p, o, d):
    with opened(need(p)) as doc:
        if k == "pdf-page-counter":
            return len(doc)
        if k == "pdf-page-dimensions":
            return [(pg.rect.width, pg.rect.height) for pg in doc]
        if k == "pdf-version":
            return doc.metadata["format"]
        if k == "pdf-attachments":
            return doc.embfile_names()
        if k == "pdf-fonts":
            return sorted({f[3] for pg in doc for f in pg.get_fonts()})
        if k == "pdf-color-space":
            return {
                "images": sorted({x[5] for pg in doc for x in pg.get_images()}),
                "text_channels": sorted(
                    {
                        len(x["color"])
                        for pg in doc
                        for x in pg.get_drawings()
                        if x.get("color")
                    }
                ),
            }
        if k == "pdf-structure":
            return {
                "catalog": doc.pdf_catalog(),
                "objects": doc.xref_length(),
                "outline": doc.get_toc(),
            }
        if k == "pdf-size-analyzer":
            return {
                "bytes": p[0].stat().st_size,
                "images_per_page": [len(pg.get_images()) for pg in doc],
                "pages": len(doc),
            }
        if k == "pdf-inspector":
            return {
                "metadata": doc.metadata,
                "pages": len(doc),
                "permissions": doc.permissions,
            }
        if k == "pdf-to-markdown":
            from markdownify import markdownify

            return "\n\n".join(markdownify(pg.get_text("html")) for pg in doc)
        s = "\n".join(
            pg.get_text("html" if k == "pdf-to-html" else "text") for pg in doc
        )
        if k == "pdf-word-counter":
            return len(s.split())
        if k == "pdf-compare":
            need(p, 2)
            with opened(p[1]) as other:
                b = "\n".join(pg.get_text() for pg in other)
                return (
                    "\n".join(
                        difflib.unified_diff(
                            s.splitlines(), b.splitlines(), lineterm=""
                        )
                    )
                    or "Identical text"
                )
        return s


@tool(
    "pdf-viewer pdf-presentation pdf-screenshot pdf-to-images pdf-to-jpg pdf-to-png pdf-to-webp pdf-images",
    kind="pdf",
    pages="all",
    dpi="110",
)
def render(k, t, p, o, d):
    from PIL import Image

    with opened(need(p)) as doc:
        selection = pages(o["pages"], len(doc))
        if len(selection) > 128:
            raise ValueError("Select up to 128 pages")
        for i in selection:
            pg = doc[i]
            if k == "pdf-images":
                for x in pg.get_images():
                    data = doc.extract_image(x[0])
                    (d / f"image-{x[0]}.bin").with_suffix(
                        "." + data["ext"]
                    ).write_bytes(data["image"])
                continue
            dpi = bounded(o["dpi"], 36, 400)
            if pg.rect.get_area() * (dpi / 72) ** 2 > 40000000:
                raise ValueError("Lower the DPI")
            pix = pg.get_pixmap(dpi=dpi)
            ext = k[7:] if k in ("pdf-to-jpg", "pdf-to-webp") else "png"
            Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(
                d / f"page-{i + 1:04}.{ext}"
            )


@tool("pdf-merge merge-pdf pdf-interleave", kind="pdf")
def combine(k, t, p, o, d):
    from contextlib import ExitStack

    import pymupdf as pdf

    with ExitStack() as stack, pdf.open() as result:
        need(p, 2)
        docs = [stack.enter_context(opened(f)) for f in p]
        if k == "pdf-interleave":
            for i in range(max(map(len, docs))):
                for doc in docs:
                    if i < len(doc):
                        result.insert_pdf(doc, from_page=i, to_page=i)
        else:
            for doc in docs:
                result.insert_pdf(doc)
        result.save(d / "combined.pdf", garbage=4, deflate=True)


@tool(
    "pdf-split split-pdf pdf-compress pdf-reverse pdf-remove-metadata pdf-delete-blank pdf-flatten",
    kind="pdf",
)
@tool(
    "pdf-extract pdf-delete-pages pdf-duplicate pdf-reorder pdf-organizer",
    kind="pdf",
    pages="1",
)
@tool("pdf-rotate", kind="pdf", pages="all", degrees=("90", "180", "270"))
@tool("pdf-extract-odd-even", kind="pdf", which=("odd", "even"))
@tool(
    "pdf-protect pdf-change-password pdf-restrict pdf-unlock",
    kind="secret",
    password="",
    new_password="",
)
def organize(k, t, p, o, d):
    import pymupdf as pdf

    with opened(need(p), o.get("password", "")) as doc:
        ids = pages(o.get("pages"), len(doc))
        all_ids = list(range(len(doc)))
        args = {}
        if k.endswith("split") or k == "split-pdf":
            if len(doc) > 128:
                raise ValueError("Limit is 128 pages")
            for i in all_ids:
                with pdf.open() as part:
                    part.insert_pdf(doc, from_page=i, to_page=i)
                    part.save(d / f"page-{i + 1:04}.pdf")
            return
        if k == "pdf-remove-metadata":
            doc.set_metadata({})
            doc.del_xml_metadata()
        elif k == "pdf-flatten":
            doc.bake()
        elif k == "pdf-rotate":
            for i in ids:
                doc[i].set_rotation((doc[i].rotation + int(o["degrees"])) % 360)
        elif k == "pdf-reverse":
            doc.select(all_ids[::-1])
        elif k == "pdf-delete-pages":
            doc.select([i for i in all_ids if i not in ids])
        elif k == "pdf-delete-blank":
            keep = [
                i
                for i in all_ids
                if doc[i].get_text().strip()
                or doc[i].get_images()
                or doc[i].get_drawings()
                or doc[i].first_annot
                or doc[i].first_widget
            ]
            if not keep:
                raise ValueError("All pages are blank")
            doc.select(keep)
        elif k == "pdf-duplicate":
            doc.select([i for i in all_ids for _ in range(2 if i in ids else 1)])
        elif k == "pdf-extract-odd-even":
            doc.select(all_ids[0 if o["which"] == "odd" else 1 :: 2])
        elif k in ("pdf-extract", "pdf-reorder", "pdf-organizer"):
            doc.select(ids)
        elif "password" in o and k != "pdf-unlock":
            if not o["new_password"]:
                raise ValueError("Enter a new password")
            restricted = k == "pdf-restrict"
            args = {
                "encryption": pdf.PDF_ENCRYPT_AES_256,
                "owner_pw": o["new_password"],
                "user_pw": "" if restricted else o["new_password"],
                "permissions": pdf.PDF_PERM_PRINT if restricted else -1,
            }
        doc.save(
            d / "result.pdf",
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            use_objstms=1,
            **args,
        )


@tool(
    "pdf-n-up pdf-booklet pdf-resize pdf-margins",
    kind="pdf",
    margin="12",
    paper=("a4", "letter", "a3"),
)
@tool("pdf-crop", kind="pdf", margin="12")
def impose(k, t, p, o, d):
    import pymupdf as pdf

    with opened(need(p)) as doc, pdf.open() as out:
        m = bounded(o["margin"], 0, 200)
        if k == "pdf-crop":
            for page in doc:
                page.set_cropbox(page.cropbox + (m, m, -m, -m))
            doc.save(d / "cropped.pdf")
            return
        order = list(range(len(doc)))
        cols = 2 if k in ("pdf-n-up", "pdf-booklet") else 1
        if k == "pdf-booklet":
            n = math.ceil(len(doc) / 4) * 4
            order = [
                a for i in range(0, n // 2, 2) for a in (n - i - 1, i, i + 1, n - i - 2)
            ]
        for j, i in enumerate(order):
            w, h = pdf.paper_size(o["paper"])
            if cols == 2:
                w, h = h / 2, w
            if k == "pdf-margins":
                w, h = doc[i].rect.width + m * 2, doc[i].rect.height + m * 2
            if j % cols == 0:
                page = out.new_page(width=w * cols, height=h)
            if i < len(doc):
                x = j % cols * w
                page.show_pdf_page(pdf.Rect(x + m, m, x + w - m, h - m), doc, i)
        out.save(d / "layout.pdf")


@tool(
    "pdf-editor pdf-annotate pdf-sign pdf-watermark pdf-header-footer",
    kind="pdf",
    pages="all",
    label="Example",
    x="40",
    y="60",
    size="16",
)
@tool("pdf-redact pdf-watermark-remover", kind="pdf", pages="all", find="Example")
@tool("pdf-page-numbers pdf-bates pdf-add-date", kind="pdf", prefix="", first="1")
def stamp(k, t, p, o, d):
    with opened(need(p)) as doc:
        count = 0
        for i in pages(o.get("pages"), len(doc)):
            pg = doc[i]
            if "find" in o:
                for r in pg.search_for(o["find"]):
                    pg.add_redact_annot(r, fill=(1, 1, 1))
                    count += 1
                pg.apply_redactions()
            elif "label" in o:
                pos = (float(o["x"]), float(o["y"]))
                if k == "pdf-annotate":
                    pg.add_text_annot(pos, o["label"])
                else:
                    pg.insert_text(
                        pos,
                        o["label"],
                        fontsize=bounded(o["size"], 5, 150),
                        fontname="heit" if k == "pdf-sign" else "helv",
                        fill_opacity=0.35 if k == "pdf-watermark" else 1,
                    )
            else:
                n = int(o["first"]) + i
                v = (
                    datetime.date.today().isoformat()
                    if k == "pdf-add-date"
                    else f"{n:06}"
                    if k == "pdf-bates"
                    else str(n)
                )
                pg.insert_text((32, pg.rect.height - 24), o["prefix"] + v)
        if "find" in o and not count:
            raise ValueError("No matching text. Scans require OCR.")
        doc.save(d / "marked.pdf", garbage=4, deflate=True)


@tool(
    "pdf-studio",
    kind="pdf",
    action=(
        "reorder",
        "rotate",
        "number",
        "compress",
        "text",
        "extract",
        "crop",
        "split",
    ),
    pages="all",
    label="Example",
    degrees=("90", "180", "270"),
    margin="20",
)
def studio(k, t, p, o, d):
    from . import dispatch

    mode = o["action"]
    key = {"number": "pdf-page-numbers", "text": "pdf-editor"}.get(mode, "pdf-" + mode)
    from . import ACTIONS

    opts = {name: o[name] for name in ACTIONS[key].options if name in o}
    return dispatch(key, t, p, opts, d)
