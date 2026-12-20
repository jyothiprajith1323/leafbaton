"""Talk to the server with the official MCP Python SDK client. Skipped when `mcp` is not installed."""
import asyncio
import json
import sys
import unittest

from helpers import Sandbox

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:  # pragma: no cover
    ClientSession = None


@unittest.skipIf(ClientSession is None, "official MCP SDK not installed")
class OfficialClient(Sandbox):
    def test_initialize_discover_call_and_read(self):
        alpha = str(self.repo("alpha"))

        async def scenario():
            params = StdioServerParameters(command=sys.executable, args=["-m", "leafbaton", "mcp"], env=self.env)
            async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                saved = await session.call_tool("save_checkpoint",
                                                {"path": alpha, "agent": "sdk", "next_action": "from the sdk"})
                got = await session.call_tool("get_context", {"path": alpha})
                resources = (await session.list_resources()).resources
                body = await session.read_resource(resources[0].uri)
                return tools, saved, got, body

        tools, saved, got, body = asyncio.run(scenario())
        self.assertEqual(len(tools), 9)
        self.assertNotIn("Error", saved.content[0].text)
        self.assertIn("from the sdk", json.loads(got.content[0].text)["context"])
        self.assertIn("from the sdk", body.contents[0].text)


if __name__ == "__main__":
    unittest.main()
