"""Drive the MCP server the way an AI app does. Skipped without the optional mcp install."""
import asyncio
from contextlib import redirect_stdout
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "sdk/python/src"
sys.path.insert(0, str(SOURCE))
from bloodvector import AgentMemory, BloodVector
from bloodvector import mcp_server


@unittest.skipUnless(find_spec("mcp"), "needs the optional mcp install")
class McpTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = directory.name

    def app(self, mode="auto"):
        """A separate server process, as each app starts its own."""
        from mcp import Client, StdioServerParameters
        paths = [str(SOURCE), os.environ.get("PYTHONPATH", "")]
        return Client(StdioServerParameters(
            command=sys.executable,
            args=["-m", "bloodvector.mcp_server", "--path", self.path],
            env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, paths))},
        ), mode=mode)

    async def call(self, app, tool, **arguments):
        result = await app.call_tool(tool, arguments)
        self.assertFalse(result.is_error, result.content)
        return result.structured_content

    async def test_tools_in_both_protocol_generations(self):
        for mode in ("legacy", "auto"):
            async with self.app(mode) as app:
                tools = {tool.name for tool in (await app.list_tools()).tools}
                self.assertEqual(tools, {"remember", "recall", "forget"})
                saved = await self.call(app, "remember", text="I prefer Python.")
                self.assertEqual(saved, await self.call(app, "remember", text="I prefer Python."))
                found = (await self.call(app, "recall", query="python"))["memories"]
                self.assertEqual([m["text"] for m in found], ["I prefer Python."])
                self.assertEqual(found[0]["memory_id"], saved["memory_id"])
                self.assertEqual(await self.call(app, "forget", **saved), {"forgotten": True})
                self.assertEqual(await self.call(app, "forget", **saved), {"forgotten": False})
                self.assertEqual(await self.call(app, "recall", query="python"), {"memories": []})
            self.assertNotIn(b"Python", Path(self.path, "vectors.wal").read_bytes())

    async def test_apps_open_together_share_every_write(self):
        async with self.app() as first, self.app() as second, self.app() as third:
            await asyncio.gather(*(
                self.call(app, "remember", text=f"note {name} {i}")
                for i in range(10) for name, app in enumerate((first, second, third))))
            for app in (first, second, third):
                found = (await self.call(app, "recall", query="note", limit=50))["memories"]
                self.assertEqual(len({m["text"] for m in found}), 30)

    async def test_python_sdk_shares_the_same_memories(self):
        async with self.app() as app:
            with AgentMemory("shared", "default", path=self.path) as memory:
                memory.remember("saved from Python", metadata={"source": "sdk"})
            found = (await self.call(app, "recall", query="saved"))["memories"]
            self.assertEqual(found[0]["metadata"], {"source": "sdk"})

    async def test_bad_input_is_reported(self):
        async with self.app() as app:
            for tool, arguments, message in (
                ("remember", {"text": "  "}, "nonempty"),
                ("remember", {"text": "x", "importance": 2}, "importance"),
                ("recall", {"query": "x", "limit": 0}, "limit"),
            ):
                result = await app.call_tool(tool, arguments)
                self.assertTrue(result.is_error)
                self.assertIn(message, result.content[0].text)

    async def test_held_database_gives_a_clear_error(self):
        from mcp import Client
        server = mcp_server._build(mcp_server._Store(self.path, "a", "u", None, lock_wait=0.1))
        async with Client(server) as app:
            with BloodVector(self.path):
                result = await app.call_tool("recall", {"query": "x"})
                self.assertTrue(result.is_error)
                self.assertIn("Another program", result.content[0].text)
            await self.call(app, "recall", query="x")

    def test_check_prints_a_usable_configuration(self):
        output = io.StringIO()
        with redirect_stdout(output):
            mcp_server.main(["--check", "--path", self.path])
        text = output.getvalue()
        self.assertTrue(text.startswith("Ready."))
        entry = json.loads(text[text.index("{"):])["mcpServers"]["bloodvector"]
        self.assertEqual(entry["command"], sys.executable)
        self.assertIn(str(Path(self.path).resolve()), entry["args"])


if __name__ == "__main__":
    unittest.main()
