import asyncio
import json
import sys
import tempfile
import unittest
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from PIL import Image

import kit


class Protocol(unittest.TestCase):
    def test_stdio(self):
        asyncio.run(self.exercise())

    async def exercise(self):
        args = StdioServerParameters(
            command=sys.executable, args=["-I", str(kit.ROOT / "launch.py"), "mcp"]
        )
        async with (
            stdio_client(args) as (reader, writer),
            ClientSession(reader, writer) as session,
        ):
            await session.initialize()
            tools = (await session.list_tools()).tools
            self.assertEqual({x.name for x in tools}, {"find", "describe", "apply"})
            size = len(json.dumps([x.model_dump(exclude_none=True) for x in tools]))
            self.assertLess(size, 3000)
            print(f"MCP discovery {len(tools)} tools, {size} JSON characters")

            async def call(tool, **args):
                r = await session.call_tool(tool, args)
                self.assertFalse(r.isError, r.content)
                return r.content[0].text

            self.assertIn("image-resize", await call("find", query="resize"))
            self.assertIn("width", await call("describe", key="image-resize"))
            self.assertEqual(
                await call("apply", key="uppercase", text="Omarchy"), "OMARCHY"
            )
            self.assertLess(
                len(await call("apply", key="uppercase", text="x" * 5000, limit=30)), 60
            )
            denied = await session.call_tool("apply", {"key": "voice-recorder"})
            self.assertTrue(denied.isError)
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "$ test.png"
                Image.new("RGB", (64, 32), "yellow").save(f)
                path = await call(
                    "apply",
                    key="image-resize",
                    files=[str(f)],
                    output=tmp,
                    options={"width": "32"},
                )
                with Image.open(path) as im:
                    self.assertEqual(im.size, (32, 16))
