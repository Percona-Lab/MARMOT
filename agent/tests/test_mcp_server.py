"""MCP server tests. Need the MCP SDK: run with  uv run --directory agent python -m unittest discover -s tests -t .
Skipped under plain python3 when the SDK is not installed."""
import asyncio
import importlib.util
import json
import os
import unittest

HAVE_MCP = importlib.util.find_spec("mcp") is not None
CASE = os.path.join(os.path.dirname(__file__), "..", "..", "test-cases", "01-ps-removed-variables")


@unittest.skipUnless(HAVE_MCP, "MCP SDK not installed")
class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import mcp_server
        cls.srv = mcp_server.mcp

    def call(self, name, args):
        result = asyncio.run(self.srv.call_tool(name, args))
        blocks = result[0] if isinstance(result, tuple) else result
        return "".join(b.text for b in blocks)

    def test_tools_listed(self):
        names = {t.name for t in asyncio.run(self.srv.list_tools())}
        self.assertEqual(names, {"marmot_check", "marmot_list_checks"})

    def test_check_returns_report(self):
        with open(os.path.join(CASE, "request.json"), encoding="utf-8") as fh:
            req = json.load(fh)
        text = self.call("marmot_check", {"request": req, "base_dir": CASE, "format": "json"})
        report = json.loads(text.split("```json\n", 1)[1].rsplit("```", 1)[0])
        self.assertEqual(report["overall_risk"], "blocker")
        self.assertEqual(len(report["findings"]), 5)

    def test_bad_request_is_a_message_not_a_crash(self):
        text = self.call("marmot_check", {"request": {"product": "ps"}})
        self.assertIn("could not use the request", text)

    def test_remote_refuses_file_paths(self):
        import mcp_server
        mcp_server.REMOTE = True
        try:
            req = {"marmot_request_version": "0.1", "product": "ps", "inputs": [{"kind": "mycnf", "path": "/etc/hosts"}]}
            self.assertIn("reads no files", self.call("marmot_check", {"request": req}))
        finally:
            mcp_server.REMOTE = False

    def test_remote_bad_inputs_are_a_message(self):
        import mcp_server
        mcp_server.REMOTE = True
        try:
            for bad in (None, 5, "x", [None]):
                with self.subTest(bad):
                    req = {"marmot_request_version": "0.1", "product": "ps", "inputs": bad}
                    self.assertIn("could not use the request", self.call("marmot_check", {"request": req}))
        finally:
            mcp_server.REMOTE = False

    def test_unknown_format_is_a_message(self):
        req = {"marmot_request_version": "0.1", "product": "ps", "inputs": [{"kind": "mycnf", "content": "[mysqld]\n"}]}
        self.assertIn("markdown, json or both", self.call("marmot_check", {"request": req, "format": "xml"}))

    def test_bearer_auth(self):
        import mcp_server
        seen = []

        async def app(scope, receive, send):
            seen.append(scope["path"])

        async def run(headers):
            sent = []

            async def send(msg):
                sent.append(msg)
            await mcp_server.BearerAuth(app, "s3cret")({"type": "http", "path": "/mcp", "headers": headers}, None, send)
            return sent[0]["status"] if sent else 200

        self.assertEqual(asyncio.run(run([])), 401)
        self.assertEqual(asyncio.run(run([(b"authorization", b"Bearer wrong")])), 401)
        self.assertEqual(asyncio.run(run([(b"authorization", b"Bearer s3cret")])), 200)
        self.assertEqual(seen, ["/mcp"])


if __name__ == "__main__":
    unittest.main()
