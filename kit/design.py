import colorsys

from . import bounded, tool


@tool(
    "color-tools palette-generator color-converter color-harmony color-blindness-simulator hex-to-rgb",
    "#437acf",
)
@tool("rgb-to-cmyk", "60 144 224")
@tool("contrast-checker gradient-generator", "#113050", second="#ffffff")
def color(k, t, p, o, d):
    from PIL import ImageColor

    def rgb(x):
        return tuple(
            a / 255
            for a in (
                tuple(map(int, x.replace(",", " ").split()))
                if x[0].isdigit()
                else ImageColor.getrgb(x)
            )[:3]
        )

    def hx(x):
        return "#{:02x}{:02x}{:02x}".format(*tuple(round(a * 255) for a in x))

    def lum(x):
        return sum(
            w * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
            for w, v in zip((0.2126, 0.7152, 0.0722), x, strict=True)
        )

    c = rgb(t.strip())
    h, lightness, s = colorsys.rgb_to_hls(*c)
    if k == "contrast-checker":
        a, b = sorted([lum(c), lum(rgb(o["second"]))])
        r = (b + 0.05) / (a + 0.05)
        return {"ratio": round(r, 3), "AA": r >= 4.5, "AAA": r >= 7}
    if k == "gradient-generator":
        return f"background: linear-gradient(135deg, {hx(c)}, {hx(rgb(o['second']))});"
    if k == "color-blindness-simulator":
        a, b, e = c
        return {
            "deuteranopia": hx(
                (0.625 * a + 0.375 * b, 0.7 * a + 0.3 * b, 0.3 * b + 0.7 * e)
            ),
            "protanopia": hx(
                (0.567 * a + 0.433 * b, 0.558 * a + 0.442 * b, 0.242 * b + 0.758 * e)
            ),
        }
    if k in ("palette-generator", "color-harmony"):
        return {
            name: [
                hx(colorsys.hls_to_rgb((h + deg / 360) % 1, lightness, s))
                for deg in angles
            ]
            for name, angles in [
                ("analogous", [-30, -15, 0, 15, 30]),
                ("triad", [0, 120, 240]),
                ("complementary", [0, 180]),
            ]
        }
    v = max(c)
    return {
        "hex": hx(c),
        "rgb": [round(a * 255) for a in c],
        "hsl": [round(h * 360), round(s * 100), round(lightness * 100)],
        "cmyk": [round((1 - x / v) * 100) if v else 0 for x in c]
        + [round((1 - v) * 100)],
    }


@tool("type-scale spacing-calculator", kind="generate", base="16", ratio="1.25")
@tool(
    "clamp-generator responsive-font-calculator",
    kind="generate",
    minimum="14",
    maximum="24",
    from_px="360",
    to_px="1440",
)
@tool("font-pairing", kind="generate", heading="serif", body="sans-serif")
def typography(k, t, p, o, d):
    if "heading" in o:
        return {key: command_font(value) for key, value in o.items()}
    if "base" in o:
        return [
            round(float(o["base"]) * float(o["ratio"]) ** i, 2) for i in range(-2, 7)
        ]
    a, b, w, h = map(float, o.values())
    r = (b - a) / (h - w)
    return f"font-size: clamp({a}px, {a - w * r:.3f}px + {100 * r:.3f}vw, {b}px);"


def command_font(value):
    from . import command

    return command("fc-match", "-f", "%{family}", "--", value).decode()


@tool(
    "css-shadow border-radius text-shadow-generator glassmorphism-generator neumorphism-generator neo-brutalism-generator css-button-generator css-blob-generator css-noise-generator background-generator mesh-gradient-generator pattern-generator noise-texture-generator css-pattern-generator",
    kind="generate",
    color="#4545bb",
    second="#dd88cc",
    size="16",
)
def design(k, t, p, o, d):
    from PIL import Image, ImageColor

    a, b = o["color"], o["second"]
    rgb = ImageColor.getrgb(a)
    other = ImageColor.getrgb(b)
    s = bounded(o["size"], 1, 512)
    if k in ("noise-texture-generator", "css-noise-generator"):
        import base64

        path = d / "noise.png"
        Image.effect_noise((256, 256), s).save(path)
        return (
            "background-image:url(data:image/png;base64,"
            + base64.b64encode(path.read_bytes()).decode()
            + ");"
            if k.startswith("css")
            else None
        )
    if k in ("background-generator", "mesh-gradient-generator", "pattern-generator"):
        import numpy as np

        x, y = np.mgrid[0:640, 0:960]
        alpha = (
            (x / 640 + y / 960) / 2
            if k.startswith("background")
            else (
                (x // s + y // s) % 2
                if k.startswith("pattern")
                else (np.sin(x / 100) + np.cos(y / 100) + 2) / 4
            )
        )
        u = alpha[..., None]
        Image.fromarray((u * rgb + (1 - u) * other).astype("uint8")).save(
            d / "background.png"
        )
        return
    return {
        "css-shadow": f"box-shadow: 0 {s // 2}px {s}px {a};",
        "border-radius": f"border-radius: {s}px;",
        "text-shadow-generator": f"text-shadow: 0 2px {s}px {a};",
        "glassmorphism-generator": f"background: color-mix(in srgb,{a} 30%,transparent); backdrop-filter: blur({s}px);",
        "neumorphism-generator": f"box-shadow: {s}px {s}px {s * 2}px {a}, -{s}px -{s}px {s * 2}px {b};",
        "neo-brutalism-generator": f"border: 3px solid {a}; box-shadow: {s}px {s}px {b};",
        "css-button-generator": f"button {{ background:{a}; color:{b}; padding:{s}px {s * 2}px; border:0; }}",
        "css-blob-generator": f"background:{a}; border-radius: 60% 40% 20% 80% / 30% 70% 30% 70%; width:{s}rem; aspect-ratio:1;",
        "css-pattern-generator": f"background:radial-gradient({a} 20%, {b} 21%) 0 0 / {s}px {s}px;",
    }[k]
