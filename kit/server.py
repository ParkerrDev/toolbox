"""Small model-facing surface. Never register hundreds of individual tools."""

import json

from mcp.server.fastmcp import FastMCP

from . import ACTIONS, CAT, run, search

server = FastMCP("Toolbox")


def available(key):
    return key in ACTIONS and ACTIONS[key].kind not in {
        "secret",
        "network",
        "interactive",
    }


@server.tool()
def find(query: str) -> str:
    """Find up to eight local utilities by task or name."""
    return (
        "\n".join(
            f"{k} {ACTIONS[k].kind}"
            for k in [x for x in search(query) if available(x)][:8]
        )
        or "No match"
    )


@server.tool()
def describe(key: str) -> str:
    """Get one utility's input example and option defaults. Lists are choices, first is default."""
    if not available(key):
        raise ValueError("Unknown or desktop-only action")
    item = ACTIONS[key]
    return json.dumps(
        {
            "name": CAT[key]["name"],
            "input": item.kind,
            "example": item.example,
            "options": item.options,
        },
        separators=(",", ":"),
    )


@server.tool()
def apply(
    key: str,
    text: str = "",
    files: list[str] | None = None,
    options: dict[str, str] | None = None,
    output: str | None = None,
    limit: int = 600,
) -> str:
    """Run locally. Use absolute files and an existing output directory for artifacts or full text. Preview up to 4000 characters."""
    if not available(key):
        raise ValueError("Unknown or desktop-only action")
    r = run(key, text, files or [], options, output, max(0, min(4000, limit)))
    result = r["text"] + (" [truncated]" if r["truncated"] else "")
    if r["files"]:
        paths = r["files"]
        result += ("\n" if result else "") + "\n".join(paths[:6])
        if len(paths) > 6:
            result += f"\n{len(paths) - 6} more in {output}"
    return result or "(empty)"
