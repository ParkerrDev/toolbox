import collections
import difflib
import html
import re
import secrets
import string
import textwrap
import unicodedata

from . import bounded, tool

sample = "Hello from Omarchy.\nA second line.\nHello from Omarchy."


@tool(
    "text-cleaner remove-duplicate-lines sort-lines reverse-lines remove-empty-lines line-numbers whitespace-visualizer duplicate-word-finder repeated-phrase-finder shuffle-lines trim-whitespace remove-extra-spaces smart-quotes duplicates-remover remove-line-breaks reverse-text caption-formatter line-break-formatter hashtag-formatter text-redactor",
    sample,
)
@tool("thread-splitter", sample, characters="280")
@tool("find-replace", sample, find="Hello", replace="Welcome")
@tool("text-file-splitter", sample, lines_per_file="1")
def lines(k, t, p, o, d):
    lines = t.splitlines()
    if k == "sort-lines":
        lines.sort(key=str.casefold)
    elif k in ("remove-duplicate-lines", "duplicates-remover"):
        lines = list(dict.fromkeys(lines))
    elif k == "remove-empty-lines":
        lines = [x for x in lines if x.strip()]
    elif k == "line-numbers":
        lines = [f"{i}  {x}" for i, x in enumerate(lines, 1)]
    elif k == "reverse-lines":
        lines.reverse()
    elif k == "shuffle-lines":
        secrets.SystemRandom().shuffle(lines)
    elif k == "reverse-text":
        return t[::-1]
    elif k == "line-break-formatter":
        return t.replace("\n\n", "\n\u200b\n")
    elif k == "hashtag-formatter":
        return " ".join(dict.fromkeys("#" + w for w in re.findall(r"\w+", t)))
    elif k == "whitespace-visualizer":
        return t.replace(" ", "·").replace("\t", "→").replace("\n", "¶\n")
    elif k == "find-replace":
        if not o["find"] or len(o["replace"]) * t.count(o["find"]) > 8000000:
            raise ValueError("Check replacement size")
        return t.replace(o["find"], o["replace"])
    elif k == "remove-line-breaks":
        return " ".join(t.split())
    elif k == "remove-extra-spaces":
        return re.sub("[ \t]+", " ", t)
    elif k == "smart-quotes":
        return re.sub(r'"([^"]*)"', "“\\1”", t).replace("'", "’")
    elif k == "text-redactor":
        return re.sub(r"[\w.+-]+@[\w.-]+|\+?[\d ()-]{7,}\d", "[redacted]", t)
    elif k in ("duplicate-word-finder", "repeated-phrase-finder"):
        a = re.findall(r"\w+", t.lower())
        n = 1 if k.startswith("duplicate") else 3
        return {
            x: v
            for x, v in collections.Counter(
                " ".join(a[i : i + n]) for i in range(len(a) - n + 1)
            ).items()
            if v > 1
        }
    elif k == "text-file-splitter":
        n = bounded(o["lines_per_file"])
        if len(lines) > n * 128:
            raise ValueError("Limit is 128 parts")
        for i in range(0, len(lines), n):
            (d / f"part-{i // n + 1}.txt").write_text("\n".join(lines[i : i + n]))
        return
    elif k == "thread-splitter":
        parts = textwrap.wrap(t, bounded(o["characters"], 20) - 16)
        return "\n\n".join(f"{i}/{len(parts)} {x}" for i, x in enumerate(parts, 1))
    elif k == "trim-whitespace":
        lines = [x.strip() for x in lines]
    else:
        lines = [" ".join(x.split()) for x in lines]
    return "\n".join(lines)


patterns = {
    "urls": r'https?://[^\s<>"]+',
    "emails": r"[\w.+-]+@[\w.-]+\.\w+",
    "hashtags": r"#\w+",
    "mentions": r"@\w+",
    "numbers": r"[-+]?\d+(?:\.\d+)?",
    "phone-numbers": r"\+?\d[\d ()-]{5,}\d",
}


@tool(
    " ".join("extract-" + x for x in patterns),
    "Call +1 212 555 0123 or @park #tools 42 https://example.org a@example.org",
)
@tool("regex-tester regex-match-extractor regex-splitter", sample, pattern=r"\w+")
@tool("regex-escape regex-library", sample)
def extract(k, t, p, o, d):
    import regex

    if k == "regex-library":
        return patterns
    if k == "regex-escape":
        return re.escape(t)
    exp = regex.compile(o.get("pattern") or patterns.get(k[8:]) or r"\w+")
    if k == "regex-splitter":
        return exp.split(t, timeout=1)
    hits = exp.finditer(t, timeout=1)
    if k == "regex-tester":
        return [[m.start(), m.end(), m.group()] for m in hits]
    return "\n".join(m.group() for m in hits)


@tool(
    "text-analyzer word-counter character-counter reading-time sentence-counter paragraph-counter line-counter syllable-counter social-character-counter reading-time-calculator",
    sample,
)
def counts(k, t, p, o, d):
    w = re.findall(r"\w+", t)
    return {
        "words": len(w),
        "characters": len(t),
        "lines": len(t.splitlines()),
        "sentences": len(re.findall(r"[^.!?\s][^.!?]*", t)),
        "paragraphs": len(re.split(r"\n\s*\n", t.strip())) if t.strip() else 0,
        "estimated_syllables": sum(
            max(1, len(re.findall("[aeiouy]+", x.lower().removesuffix("e")))) for x in w
        ),
        "reading_seconds": round(len(w) * 60 / 220),
        "X_remaining": 280 - len(t),
    }


cases = "camel-case pascal-case snake-case kebab-case slug-generator constant-case dot-case path-case lowercase uppercase title-case sentence-case uppercase-to-lowercase"


@tool(cases, "Hello New World")
@tool("case-converter", "Hello New World", style=tuple(cases.split()))
def change(k, t, p, o, d):
    k = o.get("style", k)
    words = re.findall(r"[^\W_]+", re.sub("([a-z])([A-Z])", r"\1 \2", t).lower())
    if k == "uppercase":
        return t.upper()
    if k == "title-case":
        return t.title()
    if k == "sentence-case":
        return re.sub(r"(^|[.?!]\s+)(\w)", lambda m: m[0].upper(), t.lower())
    if "lowercase" in k:
        return t.lower()
    if k == "constant-case":
        return "_".join(words).upper()
    if k in ("camel-case", "pascal-case"):
        return "".join(
            w if i == 0 and k == "camel-case" else w.capitalize()
            for i, w in enumerate(words)
        )
    return {"snake-case": "_", "path-case": "/", "dot-case": "."}.get(k, "-").join(
        words
    )


@tool("text-diff markdown-diff diff-checker json-diff", "one\ntwo", second="three")
def diff(k, t, p, o, d):
    a, b = (x.read_text() for x in p[:2]) if len(p) >= 2 else (t, o["second"])
    return (
        "\n".join(
            difflib.unified_diff(
                a.splitlines(), b.splitlines(), "before", "after", lineterm=""
            )
        )
        or "Identical"
    )


@tool(
    "markdown-editor markdown-preview markdown-to-html markdown-toc markdown-link-extractor markdown-formatter markdown-viewer",
    "# Heading\n\n[Site](https://example.com)",
)
@tool("html-to-markdown html-to-text strip-html-tags", "<b>Hi</b>")
@tool("latex-editor", r"E=mc^2")
@tool("notepad", "A note")
def markup(k, t, p, o, d):
    if k == "latex-editor":
        from matplotlib.mathtext import math_to_image

        math_to_image(
            "$" + t.strip("$") + "$", d / "formula.png", dpi=190, format="png"
        )
        return
    if k == "notepad":
        return t
    if k == "html-to-markdown":
        import markdownify

        return markdownify.markdownify(t)
    if k in ("html-to-text", "strip-html-tags"):
        from bs4 import BeautifulSoup

        return BeautifulSoup(t, "html.parser").get_text(" ", strip=True)
    if k == "markdown-toc":
        return "\n".join(
            "  " * (len(h) - 1)
            + "- ["
            + s
            + "](#"
            + change("slug-generator", s, [], {}, d)
            + ")"
            for h, s in re.findall(r"^(#+) (.*)", t, re.MULTILINE)
        )
    if k == "markdown-link-extractor":
        return re.findall(r"\]\((.*?)\)", t)
    if k == "markdown-formatter":
        return (
            re.sub(r"\n{3,}", "\n\n", "\n".join(s.rstrip() for s in t.splitlines()))
            + "\n"
        )
    from markdown_it import MarkdownIt

    return MarkdownIt("commonmark", {"html": False}).render(t)


@tool(
    "bold-text-generator italic-text-generator cursive-text-generator strikethrough-text upside-down-text small-caps-text bubble-text fancy-to-plain-text nato-alphabet leetspeak cipher-decoder",
    "Hello",
)
@tool("fancy-text-generator", "Hello", style=("bold", "italic", "cursive", "bubble"))
def fancy(k, t, p, o, d):
    if k == "cipher-decoder":
        return "\n".join(
            t.lower().translate(
                str.maketrans(
                    string.ascii_lowercase,
                    string.ascii_lowercase[i:] + string.ascii_lowercase[:i],
                )
            )
            for i in range(26)
        )
    if k == "nato-alphabet":
        return " ".join(
            dict(
                zip(
                    string.ascii_uppercase,
                    [
                        "Alfa",
                        "Bravo",
                        "Charlie",
                        "Delta",
                        "Echo",
                        "Foxtrot",
                        "Golf",
                        "Hotel",
                        "India",
                        "Juliett",
                        "Kilo",
                        "Lima",
                        "Mike",
                        "November",
                        "Oscar",
                        "Papa",
                        "Quebec",
                        "Romeo",
                        "Sierra",
                        "Tango",
                        "Uniform",
                        "Victor",
                        "Whiskey",
                        "X-ray",
                        "Yankee",
                        "Zulu",
                    ],
                    strict=True,
                )
            ).get(c, c)
            for c in t.upper()
        )
    if k == "leetspeak":
        return t.lower().translate(str.maketrans("aeiost", "431057"))
    if k == "fancy-to-plain-text":
        return unicodedata.normalize("NFKC", t.replace("\u0336", ""))
    if k == "strikethrough-text":
        return "".join(c + "\u0336" for c in t)
    if k == "upside-down-text":
        return t.lower()[::-1].translate(
            str.maketrans(string.ascii_lowercase, "ɐqɔpǝɟƃɥᴉɾʞlɯuodbɹsʇnʌʍxʎz")
        )
    if k == "small-caps-text":
        return t.lower().translate(
            str.maketrans(string.ascii_lowercase, "ᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘQʀꜱᴛᴜᴠᴡxʏᴢ")
        )
    base = {"bold": 0x1D400, "italic": 0x1D434, "bubble": 0x24B6, "cursive": 0x1D4D0}[
        o.get("style", k.split("-")[0])
    ]
    return t.translate(
        str.maketrans(
            {
                c: chr(base + i)
                for i, c in enumerate(string.ascii_uppercase + string.ascii_lowercase)
            }
        )
    )


@tool("lorem-ipsum", kind="generate", words="60")
@tool(
    "username-generator random-name haiku-generator special-characters", kind="generate"
)
@tool("myspace-profile-generator", "My music", about="My favorite bands")
def generate(k, t, p, o, d):
    pick = secrets.choice
    if k == "special-characters":
        return "→ ← ↑ ↓ ⇧ ↵ ⌘ ⌥ ✓ ✗ ☆ ★ ♡ ♥ © ® ™ ± × ÷ ≤ ≥ ∞ ≠ π λ ° ℃ € £ ¥ ¢ • … § ¶"
    if k == "myspace-profile-generator":
        return f'<section style="background:#cbe3ff;padding:1em"><h1>{html.escape(t)}</h1><h2>About me</h2><p>{html.escape(o["about"])}</p></section>'
    if k == "haiku-generator":
        return "\n".join(
            pick(x.split("|"))
            for x in [
                "Sunlight on the snow|One leaf in the wind",
                "A river carries the moon|Silent ripples cross the lake",
                "A bird takes to flight|The last star fades out",
            ]
        )
    if k == "lorem-ipsum":
        a = [
            "lorem",
            "ipsum",
            "dolor",
            "sit",
            "amet",
            "consectetur",
            "adipiscing",
            "elit",
            "sed",
            "do",
            "eiusmod",
            "tempor",
            "incididunt",
            "ut",
            "labore",
            "et",
            "dolore",
            "magna",
            "aliqua",
        ]
        return " ".join((a * 530)[: bounded(o["words"])]).capitalize() + "."
    name = (
        pick(["Robin", "Taylor", "Sage", "Ash", "Jordan", "Morgan", "Jamie"])
        + " "
        + pick(["Reed", "West", "Field", "Lake", "Brooks", "Frost", "Grey"])
    )
    return (
        name
        if k == "random-name"
        else name.replace(" ", "").lower() + str(secrets.randbelow(1000))
    )
