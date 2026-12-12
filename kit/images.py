import base64
import io
import math

from . import bounded, command, need, tool

formats = ("png", "jpg", "webp", "avif", "bmp", "gif", "tiff", "ico")


def load_image(f):
    import pillow_heif
    from PIL import Image, ImageOps

    pillow_heif.register_heif_opener()
    Image.MAX_IMAGE_PIXELS = 40000000
    if f.suffix.lower() == ".svg":
        f = io.BytesIO(
            command(
                "rsvg-convert",
                "--keep-aspect-ratio",
                "--width",
                "1200",
                stdin=f.read_bytes(),
            )
        )
    with Image.open(f) as im:
        if im.width * im.height > 40000000:
            raise ValueError("Limit is 40 megapixels")
        return ImageOps.exif_transpose(im)


def save(im, d, name, ext="png", q=88):
    from PIL import Image

    if ext == "jpg":
        bg = Image.new("RGB", im.size, "white")
        bg.paste(im, mask=im.getchannel("A") if "A" in im.getbands() else None)
        im = bg
    if ext == "ico":
        im.thumbnail((256, 256))
    if ext == "png" and q < 88:
        im = im.quantize(max(2, round(q * 2.55)))
    im.save(d / f"{name}.{ext}", quality=q, optimize=True)


def font(size):
    from PIL import ImageFont

    path = command("fc-match", "-f", "%{file}", "sans:bold").decode()
    return ImageFont.truetype(path, size)


def label(im, text, x, y, size, fill="white"):
    from PIL import ImageDraw

    ImageDraw.Draw(im).multiline_text(
        (x, y),
        text,
        fill=fill,
        font=font(size),
        stroke_width=max(1, size // 22),
        stroke_fill="black",
    )


def box(im, s):
    x, y, w, h = map(int, s.replace(",", " ").split())
    if min(x, y) < 0 or min(w, h) < 1 or x >= im.width or y >= im.height:
        raise ValueError("Choose x y width height inside the picture")
    return (x, y, min(im.width, x + w), min(im.height, y + h))


def resize(im, o):
    from PIL import Image, ImageOps

    w = bounded(o["width"], 1, 8192)
    h = bounded(o.get("height") or round(im.height * w / im.width), 1, 8192)
    if w * h > 40000000:
        raise ValueError("Limit is 40 megapixels")
    if o.get("fit") == "crop":
        return ImageOps.fit(im, (w, h), Image.Resampling.LANCZOS)
    return im.resize((w, h), Image.Resampling.LANCZOS)


@tool(
    "image-metadata exif-viewer image-dimensions image-color-picker palette-extractor color-extractor image-palette image-to-base64 image-to-text image-to-ascii image-viewer paste-image",
    kind="image",
)
def info(k, t, p, o, d):
    import numpy as np
    from PIL import ExifTags, ImageOps

    f = need(p)
    im = load_image(f)
    if k == "image-to-base64":
        if f.stat().st_size > 6 * 1024**2:
            raise ValueError("Limit is 6 MiB")
        return base64.b64encode(f.read_bytes()).decode()
    if k == "image-to-text":
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        return command("tesseract", "stdin", "stdout", stdin=buf.getvalue()).decode()
    if k in ("image-viewer", "paste-image"):
        return save(im, d, "picture")
    if k in ("exif-viewer", "image-metadata", "image-dimensions"):
        return {
            "width": im.width,
            "height": im.height,
            "mode": im.mode,
            "bytes": f.stat().st_size,
            "metadata": {
                ExifTags.TAGS.get(i, str(i)): str(v)[:300]
                for i, v in im.getexif().items()
            },
        }
    if k == "image-to-ascii":
        chars = "@%#*+=-:. "
        im = ImageOps.grayscale(im)
        im.thumbnail((100, 100))
        return "\n".join(
            "".join(chars[int(x) * 9 // 255] for x in row) for row in np.array(im)[::2]
        )
    im.thumbnail((300, 300))
    return [
        "#{:02x}{:02x}{:02x}".format(*c)
        for n, c in sorted(
            im.convert("RGB").quantize(8).convert("RGB").getcolors(), reverse=True
        )
    ]


@tool(
    "base64-to-image",
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
)
def decode(k, t, p, o, d):
    from PIL import Image

    save(
        Image.open(io.BytesIO(base64.b64decode(t.split(",")[-1], validate=True))),
        d,
        "picture",
    )


@tool(
    "heic-to-jpg heic-to-png jpg-to-png png-to-jpg jpg-to-webp png-to-webp webp-to-jpg webp-to-png avif-to-jpg avif-to-png bmp-to-png gif-to-png image-to-ico svg-to-png svg-viewer",
    kind="image",
    quality="90",
)
@tool(
    "image-convert image-converter batch-convert",
    kind="image",
    format=formats,
    quality="90",
)
@tool(
    "image-compress compress-image batch-compress image-optimizer",
    kind="image",
    format=("webp", "jpg", "avif", "png"),
    quality="75",
)
@tool(
    "image-resize resize-image batch-resize batch-images social-image-resizer",
    kind="image",
    width="1200",
    height="",
    fit=("scale", "crop"),
    format=formats,
)
@tool(
    "image-crop batch-crop image-redact image-watermark-remover image-pixelate",
    kind="image",
    region="0 0 80 60",
)
@tool(
    "image-rotate batch-rotate image-flip-rotate image-transform image-flip",
    kind="image",
    degrees="90",
    flip=("none", "horizontal", "vertical"),
)
@tool(
    "remove-metadata exif-remover circle-crop rounded-corners favicon-generator app-icon-generator",
    kind="image",
)
@tool("image-border", kind="image", color="#f4f4f4", width="12")
def convert(k, t, p, o, d):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

    need(p)
    for i, f in enumerate(p, 1):
        im = load_image(f).convert("RGBA")
        ext = k.split("-to-")[-1] if "-to-" in k else o.get("format", "png")
        if k in ("remove-metadata", "exif-remover"):
            im.info.clear()
        elif "region" in o:
            b = box(im, o["region"])
            region = im.crop(b)
            if k.endswith("crop"):
                im = region
            elif k == "image-pixelate":
                im.paste(
                    region.resize(
                        (max(1, region.width // 12), max(1, region.height // 12))
                    ).resize(region.size, 0),
                    b,
                )
            elif k == "image-watermark-remover":
                im.paste(im.filter(ImageFilter.GaussianBlur(18)).crop(b), b)
            else:
                im.paste("black", b)
        elif k == "image-border":
            im = ImageOps.expand(im, bounded(o["width"], 1, 500), fill=o["color"])
        elif "width" in o:
            im = resize(im, o)
        elif "degrees" in o:
            if k != "image-flip":
                im = im.rotate(
                    -float(o["degrees"]), expand=True, resample=Image.Resampling.BICUBIC
                )
            if o["flip"] == "horizontal" or k == "image-flip" and o["flip"] == "none":
                im = ImageOps.mirror(im)
            if o["flip"] == "vertical":
                im = ImageOps.flip(im)
        elif k in ("circle-crop", "rounded-corners"):
            if k == "circle-crop":
                im = ImageOps.fit(im, (min(im.size),) * 2)
            mask = Image.new("L", im.size)
            ImageDraw.Draw(mask).rounded_rectangle(
                (0, 0, im.width - 1, im.height - 1),
                min(im.size) / (2 if k == "circle-crop" else 8),
                fill=255,
            )
            im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
        elif k in ("favicon-generator", "app-icon-generator"):
            for size in (
                [16, 32, 48] if k.startswith("fav") else [48, 96, 128, 192, 512]
            ):
                save(ImageOps.fit(im, (size, size)), d, f"icon-{i}-{size}")
            if k.startswith("fav"):
                save(im, d, f"favicon-{i}", "ico")
            continue
        save(im, d, f"{f.stem}-{i}", ext, bounded(o.get("quality", 88), 1, 100))


filters = "grayscale-image sepia-filter invert-image duotone-generator posterize-image threshold-image emboss-image edge-detection photo-to-sketch halftone-generator pixel-art-maker colorize-image vignette-effect film-grain blur-image sharpen-image gamma-correction hue-shift solarize-image image-color-blindness image-blur add-grain-to-image"


def effect(k, im, v, color):
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    g = ImageOps.grayscale(im)
    if k == "grayscale-image":
        return g
    if k == "sepia-filter":
        return ImageOps.colorize(g, "#29180b", "#fff2d2")
    if k == "invert-image":
        return ImageOps.invert(im)
    if k in ("duotone-generator", "colorize-image"):
        return ImageOps.colorize(
            g, color, "#fff6cf" if k.startswith("duo") else "white"
        )
    if k == "posterize-image":
        return ImageOps.posterize(im, max(1, round(v * 8)))
    if k == "threshold-image":
        return g.point(lambda x: 255 if x >= 255 * v else 0)
    if k == "emboss-image":
        return im.filter(ImageFilter.EMBOSS)
    if k == "edge-detection":
        return g.filter(ImageFilter.FIND_EDGES)
    if k == "photo-to-sketch":
        return ImageOps.invert(
            g.filter(ImageFilter.CONTOUR).filter(ImageFilter.FIND_EDGES)
        )
    if k == "halftone-generator":
        return g.convert("1")
    if k == "pixel-art-maker":
        return im.resize((max(1, im.width // 10), max(1, im.height // 10))).resize(
            im.size, 0
        )
    if k == "vignette-effect":
        return Image.composite(
            Image.new("RGB", im.size),
            im,
            Image.radial_gradient("L").resize(im.size).point(lambda x: x * v),
        )
    if "grain" in k:
        return Image.blend(im, Image.effect_noise(im.size, 50).convert("RGB"), v / 2)
    if "blur" in k:
        return im.filter(ImageFilter.GaussianBlur(v * 16))
    if k == "sharpen-image":
        return ImageEnhance.Sharpness(im).enhance(1 + v * 6)
    if k == "gamma-correction":
        return im.point(lambda x: 255 * (x / 255) ** (0.25 + v * 3))
    if k == "hue-shift":
        h, s, b = im.convert("HSV").split()
        return Image.merge(
            "HSV", (h.point(lambda x: (x + int(255 * v)) % 256), s, b)
        ).convert("RGB")
    if k == "solarize-image":
        return ImageOps.solarize(im, int(255 * v))
    return Image.fromarray(
        (np.array(im) @ np.array([[0.625, 0.7, 0], [0.375, 0.3, 0.3], [0, 0, 0.7]]))
        .clip(0, 255)
        .astype("uint8")
    )


@tool(filters, kind="image", strength="50", color="#382258")
@tool(
    "image-filters image-effects",
    kind="image",
    effect=tuple(filters.split()),
    strength="50",
    color="#382258",
)
@tool(
    "photo-editor",
    kind="image",
    crop="",
    degrees="0",
    brightness="100",
    contrast="100",
    saturation="100",
    effect=("none", *filters.split()),
    caption="",
    position="10 10",
    size="32",
    opacity="100",
    format=formats,
)
@tool(
    "image-watermark watermark-image meme-generator add-caption add-text-to-image",
    kind="image",
    caption="Text",
    position="10 10",
    size="32",
    opacity="90",
)
@tool(
    "remove-background remove-white-background signature-extractor green-screen-remover",
    kind="image",
    tolerance="45",
)
def edit(k, t, p, o, d):
    import numpy as np
    from PIL import Image, ImageEnhance

    im = load_image(need(p)).convert("RGBA")
    if o.get("crop"):
        im = im.crop(box(im, o["crop"]))
    if "degrees" in o:
        im = im.rotate(-float(o["degrees"]), expand=True)
        for field, fn in [
            ("contrast", ImageEnhance.Contrast),
            ("brightness", ImageEnhance.Brightness),
            ("saturation", ImageEnhance.Color),
        ]:
            im = fn(im).enhance(bounded(o[field], 0, 300) / 100)
    if "tolerance" in o:
        arr = np.array(im.convert("RGB")).astype("int16")
        target = (
            arr[0, 0]
            if k == "remove-background"
            else [0, 255, 0]
            if k.startswith("green")
            else [255] * 3
        )
        dist = np.linalg.norm(arr - target, axis=2)
        im.putalpha(
            Image.fromarray(
                ((dist - bounded(o["tolerance"], 0, 254)) * 6)
                .clip(0, 255)
                .astype("uint8")
            )
        )
    name = o.get("effect", k)
    if name in filters.split():
        alpha = im.getchannel("A")
        im = effect(
            name,
            im.convert("RGB"),
            bounded(o.get("strength", 50), 0, 100) / 100,
            o.get("color", "#443355"),
        ).convert("RGBA")
        im.putalpha(alpha)
    if "caption" in o:
        x, y = map(int, o["position"].split())
        layer = Image.new("RGBA", im.size)
        for f in p[1:]:
            layer.alpha_composite(load_image(f).convert("RGBA"), (x, y))
        if o["caption"]:
            label(layer, o["caption"], x, y, bounded(o["size"], 1, 512))
        layer.putalpha(
            layer.getchannel("A").point(
                lambda a: a * bounded(o["opacity"], 0, 100) / 100
            )
        )
        im.alpha_composite(layer)
    save(im, d, "edited", o.get("format", "png"))


@tool("split-image image-split", kind="image", columns="2", rows="2")
@tool("gif-maker gif-maker-media", kind="image", milliseconds="200")
@tool("gif-flip-rotate", kind="image", degrees="90", mirror=("yes", "no"))
@tool("tier-list-maker", kind="image", tiers="S A B C D F")
@tool(
    "image-combine contact-sheet sprite-sheet-generator screenshot-stitch-vertical screenshot-stitch-horizontal image-compare image-comparison",
    kind="image",
)
def layout(k, t, p, o, d):
    from PIL import Image, ImageChops, ImageOps, ImageSequence

    im = load_image(need(p))
    if "columns" in o:
        w, h = (
            bounded(o["columns"], 1, min(10, im.width)),
            bounded(o["rows"], 1, min(10, im.height)),
        )
        for i in range(w):
            for j in range(h):
                save(
                    im.crop(
                        (
                            i * im.width // w,
                            j * im.height // h,
                            (i + 1) * im.width // w,
                            (j + 1) * im.height // h,
                        )
                    ),
                    d,
                    f"tile-{j + 1}-{i + 1}",
                )
        return
    if k.startswith("gif"):
        if k == "gif-flip-rotate":
            with Image.open(p[0]) as im:
                if im.n_frames * im.width * im.height > 80000000:
                    raise ValueError("GIF too large")
                frames = [
                    (ImageOps.mirror(x) if o["mirror"] == "yes" else x)
                    .convert("RGBA")
                    .rotate(-float(o["degrees"]), expand=True)
                    for x in ImageSequence.Iterator(im)
                ]
        else:
            frames = [load_image(x).convert("RGBA") for x in p]
        frames[0].save(
            d / "animation.gif",
            save_all=True,
            append_images=frames[1:],
            duration=bounded(o.get("milliseconds", 100)),
            loop=0,
        )
        return
    if k.startswith("image-compa"):
        need(p, 2)
        return save(
            ImageChops.difference(
                im.convert("RGB"), load_image(p[1]).convert("RGB").resize(im.size)
            ),
            d,
            "difference",
        )
    images = []
    total = 0
    for f in p:
        image = load_image(f).convert("RGBA")
        total += image.width * image.height
        if total > 80000000:
            raise ValueError("Select fewer pictures")
        images.append(image)
    if k == "tier-list-maker":
        from PIL import ImageDraw

        names = o["tiers"].split()
        if not names or len(names) > 128:
            raise ValueError("Assign one tier per image")
        ranks = list(dict.fromkeys(names))
        used = [names[i] if i < len(names) else names[-1] for i in range(len(images))]
        width = 80 + max(4, max(used.count(rank) for rank in ranks)) * 120
        if width * 120 * len(ranks) > 40000000:
            raise ValueError("Choose fewer rows")
        sheet = Image.new("RGBA", (width, 120 * len(ranks)), "#252633")
        draw = ImageDraw.Draw(sheet)
        for j, rank in enumerate(ranks):
            top = j * 120
            draw.rectangle(
                (0, top, 79, top + 118),
                ["#e75e63", "#df8847", "#dec34e", "#72c376", "#68abe5", "#9572d8"][
                    j % 6
                ],
            )
            label(sheet, rank, 16, top + 42, 25)
            for i, x in enumerate(
                pic for pic, r in zip(images, used, strict=True) if r == rank
            ):
                x.thumbnail((116, 116))
                sheet.alpha_composite(x, (80 + i * 120, top + 2))
        return save(sheet, d, "tiers")
    across = k.endswith("horizontal") or k == "image-combine"
    if k.startswith("screenshot") or across:
        w, h = (
            (sum(x.width for x in images), max(x.height for x in images))
            if across
            else (max(x.width for x in images), sum(x.height for x in images))
        )
        if w * h > 40000000:
            raise ValueError("Combined image too large")
        sheet = Image.new("RGBA", (w, h))
        offset = 0
        for x in images:
            sheet.paste(x, (offset, 0) if across else (0, offset))
            offset += x.width if across else x.height
    else:
        n = math.ceil(math.sqrt(len(images)))
        sheet = Image.new(
            "RGBA", (n * 256, math.ceil(len(images) / n) * 192), "#252633"
        )
        for i, x in enumerate(images):
            x.thumbnail((192, 192))
            sheet.paste(x, (i % n * 256 + 64, i // n * 192))
    save(sheet, d, "sheet")


social = {
    "instagram-post-image": (1080, 1080),
    "instagram-story-image": (1080, 1920),
    "x-post-image": (1600, 900),
    "x-header-image": (1500, 500),
    "linkedin-post-image": (1200, 627),
    "linkedin-banner-image": (1584, 396),
    "youtube-thumbnail-image": (1280, 720),
    "youtube-banner-image": (2560, 1440),
    "og-image-maker": (1200, 630),
    "profile-picture-maker": (800, 800),
}


@tool(" ".join(social), kind="image", caption="")
@tool(
    "social-image-maker placeholder-image",
    kind="generate",
    width="1200",
    height="630",
    background="#2d334a",
    caption="Hello",
)
@tool("text-favicon", kind="generate", caption="A", background="#484062")
@tool("code-to-image", 'print("Hello")', background="#222533")
@tool(
    "browser-mockup macos-window-frame windows-window-frame phone-mockup laptop-mockup screenshot-studio screenshot-mockup",
    kind="image",
    background="#456187",
    padding="48",
    caption="",
)
def frame(k, t, p, o, d):
    from PIL import Image, ImageDraw, ImageOps

    if k in social:
        pic = ImageOps.fit(load_image(need(p)), social[k])
    elif "padding" in o:
        im = load_image(need(p)).convert("RGB")
        pad = bounded(o["padding"], 1, 400)
        if k == "phone-mockup":
            im = ImageOps.fit(im, (375, 812))
        if k == "laptop-mockup":
            im = ImageOps.fit(im, (1152, 720))
        pic = Image.new(
            "RGB", (im.width + 2 * pad + 16, im.height + 2 * pad + 48), o["background"]
        )
        draw = ImageDraw.Draw(pic)
        draw.rounded_rectangle(
            (pad, pad, pic.width - pad, pic.height - pad), 12, "#202128"
        )
        pic.paste(im, (pad + 8, pad + 38))
        if k == "windows-window-frame":
            label(pic, "_   □   ×", pic.width - pad - 75, pad + 7, 14)
        elif k == "laptop-mockup":
            draw.rounded_rectangle(
                (
                    pad // 2,
                    pic.height - pad - 3,
                    pic.width - pad // 2,
                    pic.height - pad + 6,
                ),
                4,
                "silver",
            )
        elif k == "phone-mockup":
            draw.ellipse(
                (pic.width // 2 - 5, pad + 10, pic.width // 2 + 5, pad + 20), "#070708"
            )
        else:
            for i, c in enumerate(["#ed6a5f", "#f6be50", "#61c454"]):
                x = pad + 14 + i * 18
                draw.ellipse((x, pad + 13, x + 10, pad + 23), c)
    else:
        pic = Image.new(
            "RGB",
            (
                bounded(o.get("width", 128), 1, 6000),
                bounded(o.get("height", 128), 1, 6000),
            ),
            o["background"],
        )
        if k == "code-to-image":
            pic = Image.new(
                "RGB", (1100, min(4000, 80 + 30 * len(t.splitlines()))), o["background"]
            )
    s = o.get("caption", t)
    if s:
        label(
            pic,
            s,
            12,
            10,
            80
            if k == "text-favicon"
            else 20
            if k == "code-to-image"
            else max(12, pic.width // 20),
        )
    save(pic, d, "frame", "ico" if k == "text-favicon" else "png")


@tool("svg-optimizer svg-tools svg-inspector", kind="image")
@tool("font-viewer font-inspector", kind="file", phrase="The quick brown fox 123")
def inspect(k, t, p, o, d):
    f = need(p)
    if k.startswith("svg"):
        from defusedxml.ElementTree import parse

        root = parse(f).getroot()
        if k == "svg-inspector":
            return {"attributes": root.attrib, "elements": sum(1 for _ in root.iter())}
        from scour.scour import scourString

        (d / "optimized.svg").write_text(scourString(f.read_text()))
    else:
        from PIL import Image, ImageDraw, ImageFont

        font = ImageFont.truetype(str(f), 40)
        im = Image.new("RGB", (1100, 120), "white")
        ImageDraw.Draw(im).text((12, 24), o["phrase"], font=font, fill="black")
        save(im, d, "specimen")
        return font.getname()
