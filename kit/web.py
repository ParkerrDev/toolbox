import html
import http
import ipaddress
import json
import mimetypes
import re
import shlex
import stat
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

from . import bounded, command, tool

url = "https://example.org/path?utm_source=test&item=1"


@tool(
    "url-encoder url-encode url-decoder html-entities html-decode url-parser url-cleaner utm-cleaner query-string-parser",
    url,
)
@tool("query-string-builder", '{"q":"hello world"}')
@tool(
    "utm-builder",
    "https://example.org",
    source="news",
    medium="email",
    campaign="launch",
)
@tool("mailto-link-generator", "hello@example.org", subject="Hello", body="")
@tool("github-url-parser", "https://github.com/owner/project/blob/master/file.py")
def links(k, t, p, o, d):
    if k == "query-string-builder":
        return urlencode(json.loads(t), doseq=True)
    if k == "mailto-link-generator":
        return "mailto:" + quote(t, safe="@") + "?" + urlencode(o, quote_via=quote)
    if k == "html-entities":
        return html.escape(t)
    if k == "html-decode":
        return html.unescape(t)
    if k.startswith("url-encod"):
        return quote(t, safe="")
    if k == "url-decoder":
        return unquote(t)
    u = urlsplit(t.strip())
    args = parse_qsl(u.query, keep_blank_values=True)
    if k == "url-parser":
        return u._asdict()
    if k == "github-url-parser":
        owner, repo, *path = u.path.strip("/").split("/")
        return {"owner": owner, "repo": repo.removesuffix(".git"), "path": path}
    if k == "query-string-parser":
        return parse_qsl(u.query or t.lstrip("?"), keep_blank_values=True)
    args = [
        (a, b)
        for a, b in args
        if not a.lower().startswith("utm_")
        and (k == "utm-cleaner" or a not in ("fbclid", "gclid", "msclkid"))
    ]
    if k == "utm-builder":
        args.extend(("utm_" + a, b) for a, b in o.items())
    return urlunsplit(u._replace(query=urlencode(args)))


@tool(
    "curl-generator fetch-generator axios-generator httpie-generator",
    "https://example.org",
    method=("GET", "POST", "PUT", "DELETE"),
    body="",
)
@tool("curl-converter", "curl https://example.org")
def client(k, t, p, o, d):
    if k == "curl-converter":
        import argparse

        parser = argparse.ArgumentParser(add_help=False, exit_on_error=False)
        parser.add_argument("url")
        parser.add_argument("-X", "--request")
        parser.add_argument("-d", "--data")
        parser.add_argument("-H", "--header", action="append", default=[])
        args = parser.parse_args(shlex.split(t)[1:])
        t = args.url
        v = {
            "method": args.request or ("POST" if args.data else "GET"),
            "headers": dict(s.split(":", 1) for s in args.header),
        }
        if args.data:
            v["body"] = args.data
    else:
        v = {"method": o["method"]}
        if o["body"]:
            v["body"] = o["body"]
    if k == "curl-generator":
        return shlex.join(
            ["curl", "-X", v["method"]]
            + (["--data-raw", o["body"]] if o["body"] else [])
            + ["--", t]
        )
    if k == "httpie-generator":
        return (
            "printf %s " + shlex.quote(o["body"]) + " | " if o["body"] else ""
        ) + shlex.join(["http", o["method"], t])
    if k == "axios-generator":
        return (
            "axios("
            + json.dumps({"url": t, "method": o["method"], "data": o["body"]})
            + ")"
        )
    return "fetch(" + json.dumps(t) + "," + json.dumps(v) + ")"


@tool("http-client redirect-chain-tracer", "https://example.org", kind="network")
@tool("what-is-my-ip", kind="network")
@tool("ip-location", "1.1.1.1", kind="network")
def request(k, t, p, o, d):
    import httpx

    if k == "what-is-my-ip":
        t = "https://api.ipify.org"
    if k == "ip-location":
        t = f"https://ipinfo.io/{ipaddress.ip_address(t.strip())}/json"
    if urlsplit(t).scheme not in ("http", "https"):
        raise ValueError("Enter an HTTP URL")
    with httpx.stream(
        "GET", t, follow_redirects=k == "redirect-chain-tracer", timeout=10
    ) as r:
        if k == "redirect-chain-tracer":
            return [[x.status_code, str(x.url)] for x in [*r.history, r]]
        data = next(r.iter_bytes(65536), b"").decode(errors="replace")
        return (
            {"status": r.status_code, "headers": dict(r.headers), "body": data}
            if k == "http-client"
            else data
        )


@tool(
    "meta-tag-generator serp-snippet-preview",
    "Page title",
    description="Summary",
    url="https://example.org",
)
@tool(
    "meta-tag-checker og-preview",
    '<title>Title</title><meta property="og:title" content="Example">',
)
@tool("sitemap-viewer", "<urlset><url><loc>https://example.org</loc></url></urlset>")
def meta(k, t, p, o, d):
    from bs4 import BeautifulSoup

    if k == "meta-tag-generator":
        return (
            "<title>"
            + html.escape(t)
            + '</title>\n<meta name="description" content="'
            + html.escape(o["description"])
            + '">\n<link rel="canonical" href="'
            + html.escape(o["url"])
            + '">'
        )
    if k == "serp-snippet-preview":
        return "\n".join([o["url"], t[:60], o["description"][:160]])
    soup = BeautifulSoup(t, "html.parser")
    if k == "sitemap-viewer":
        return [x.text for x in soup.find_all("loc")]
    values = {
        x.get("name", x.get("property", "")): x.get("content", "")
        for x in soup.find_all("meta")
    }
    if k == "og-preview":
        return (
            "\n".join(
                values.get("og:" + x, "")
                for x in ("title", "description", "url", "image")
            )
            or "Missing Open Graph tags"
        )
    return {
        "title": soup.title.text if soup.title else "",
        "tags": values,
        "missing": [
            x for x in ("description", "viewport", "og:title") if x not in values
        ],
    }


@tool("subnet-calculator cidr-splitter", "192.0.2.0/24", prefix_increase="1")
@tool("ip-range-to-cidr", "192.0.2.0", end="192.0.2.124")
@tool("ipv6-calculator", "2001:db8::/64")
@tool("ip-converter", "192.0.2.1")
@tool("chmod-calculator", "755")
def addresses(k, t, p, o, d):
    if k == "chmod-calculator":
        return stat.filemode(stat.S_IFREG | int(t, 8))
    if k == "ip-converter":
        ip = ipaddress.ip_address(int(t) if t.isnumeric() else t)
        return {"decimal": int(ip), "address": str(ip), "hex": ip.packed.hex()}
    if k == "ip-range-to-cidr":
        return list(
            ipaddress.summarize_address_range(
                ipaddress.ip_address(t), ipaddress.ip_address(o["end"])
            )
        )
    n = ipaddress.ip_network(t, strict=False)
    if k == "cidr-splitter":
        return list(n.subnets(prefixlen_diff=bounded(o["prefix_increase"], 1, 10)))
    return {
        "network": str(n),
        "mask": str(n.netmask),
        "first": n[0],
        "last": n[-1],
        "size": n.num_addresses,
    }


@tool("http-status", "200")
@tool("mime-lookup", "photo.jpg")
@tool("ascii-table git-commands http-headers-reference", kind="generate")
@tool("gitignore-generator", kind="generate", stack=("Python", "Node", "Rust"))
@tool(
    "conventional-commit git-branch-name",
    "fix the launcher",
    category=("fix", "feat", "docs", "test", "refactor"),
)
@tool("semver-parser semver-calculator", "1.2.3")
@tool("token-counter", "Hello", encoding=("cl100k_base", "o200k_base"))
def dev(k, t, p, o, d):
    if k == "http-status":
        return {
            x.value: [x.phrase, x.description]
            for x in http.HTTPStatus
            if t.strip() in str(x.value)
        }
    if k == "mime-lookup":
        return (
            mimetypes.guess_all_extensions(t)
            if "/" in t
            else mimetypes.guess_type(t)[0] or "Unknown"
        )
    if k == "ascii-table":
        return "\n".join(f"{i:3} {i:02X} {chr(i)!a}" for i in range(128))
    if k == "git-commands":
        return command("git", "help", "-a").decode()
    if k == "http-headers-reference":
        return {
            "Accept": "Response formats",
            "Content-Type": "Body format",
            "Cache-Control": "Caching policy",
            "ETag": "Resource version",
            "Location": "Redirect target",
            "Vary": "Cache key fields",
            "Origin": "Request origin",
            "User-Agent": "Client identifier",
            "Content-Length": "Body bytes",
            "Content-Encoding": "Compression method",
            "Last-Modified": "Modification time",
            "Authorization": "Request credentials",
        }
    if k == "gitignore-generator":
        return {
            "Python": ".venv/\n__pycache__/\n*.pyc\n.pytest_cache/",
            "Node": "node_modules/\ndist/\n.npm/",
            "Rust": "target/",
        }[o["stack"]] + "\n.env\n"
    if k == "conventional-commit":
        return o["category"] + ": " + t
    if k == "git-branch-name":
        return o["category"] + "/" + re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    if k == "token-counter":
        import tiktoken

        return len(tiktoken.get_encoding(o["encoding"]).encode_ordinary(t))
    from semantic_version import Version

    x = Version(t)
    return {
        "major": x.major,
        "minor": x.minor,
        "patch": x.patch,
        "prerelease": x.prerelease,
        "next_major": x.next_major(),
        "next_minor": x.next_minor(),
        "next_patch": x.next_patch(),
    }


@tool("html-preview html-playground", "<h1>Preview</h1>")
@tool("css-playground", "body { color: tomato }", body="<h1>Hello</h1>")
@tool("javascript-playground", "document.body.textContent = 3 + 4")
def playground(k, t, p, o, d):
    page = {
        "css-playground": "<style>" + t + "</style>" + o.get("body", ""),
        "javascript-playground": "<script>" + t + "</script>",
    }.get(k, t)
    (d / "preview.html").write_text(
        '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src &apos;none&apos;; style-src &apos;unsafe-inline&apos;; script-src &apos;unsafe-inline&apos;; img-src data:; frame-src &apos;self&apos;"><iframe sandbox="allow-scripts" style="border:0;width:100%;height:95vh" srcdoc="'
        + html.escape(page)
        + '"></iframe>'
    )


@tool("keyboard-tester browser-info user-agent screen-test", kind="interactive")
def browser(k, t, p, o, d):
    pages = {
        "keyboard-tester": 'onkeydown=e=>{e.preventDefault();document.body.textContent=e.code+" "+e.keyCode}',
        "browser-info": 'document.body.textContent=[navigator.userAgent,navigator.language,screen.width,screen.height,navigator.hardwareConcurrency].join("\\n")',
        "user-agent": "document.body.textContent=navigator.userAgent",
        "screen-test": 'let i=0;onclick=()=>document.body.style.background=["red","green","blue","black","white"][i++%5]',
    }
    (d / "test.html").write_text(
        '<body style="font:24px monospace;white-space:pre-wrap">Click or press a key<script>'
        + pages[k]
        + "</script>"
    )
