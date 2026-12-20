import json
import subprocess
import sys
import unittest

from helpers import FAKE_TOKEN, Sandbox


class Stdio(Sandbox):
    def session(self, messages, *flags, raw=None):
        lines = raw if raw is not None else "".join(json.dumps(m) + "\n" for m in messages)
        result = subprocess.run([sys.executable, "-m", "leafbaton", "mcp", *flags], input=lines, capture_output=True,
                                text=True, encoding="utf-8", env=self.env, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(x) for x in result.stdout.splitlines()]

    def calls(self, *calls, flags=()):
        messages = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                    {"jsonrpc": "2.0", "method": "notifications/initialized"}]
        messages += [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}}
                     for i, (n, a) in enumerate(calls, 1)]
        replies = self.session(messages, *flags)[1:]
        return [r["result"] for r in replies]

    def last_mcp_call(self):
        return json.loads((self.config.state / "runtime/mcp.json").read_text(encoding="utf-8"))["mcp_ok"]["what"]

    def test_initialize_list_and_resources(self):
        self.save(self.repo("alpha"), completed=["x"])
        replies = self.session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "resources/read",
             "params": {"uri": "leafbaton://project/alpha/state"}},
            {"jsonrpc": "2.0", "id": 5, "method": "nope"}])
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-11-25")
        tools = replies[1]["result"]["tools"]
        self.assertEqual(len(tools), 9)
        hints = {t["name"]: t["annotations"] for t in tools}
        self.assertEqual({n for n, a in hints.items() if a["destructiveHint"]}, {"write_note", "update_section"})
        self.assertLess(len(json.dumps(tools)), 6000, "tool list must stay cheap for the model's context")
        self.assertEqual(replies[2]["result"]["resources"][0]["uri"], "leafbaton://project/alpha/state")
        self.assertIn("current state", replies[3]["result"]["contents"][0]["text"])
        self.assertEqual(self.last_mcp_call(), "resources/read")
        self.assertEqual(replies[4]["error"]["code"], -32601)

    def test_checkpoint_context_search_and_notes(self):
        alpha = str(self.repo("alpha"))
        saved, ctx, projects, history, found, wrote, read = self.calls(
            ("save_checkpoint", {"path": alpha, "agent": "codex", "completed": ["parser"], "next_action": "tests"}),
            ("get_context", {"path": alpha}),
            ("list_projects", {}),
            ("get_history", {"project": "alpha"}),
            ("search_memory", {"query": "parser"}),
            ("write_note", {"project": "alpha", "note": "Roadmap.md", "content": "# R\n\n## Now\nx\n", "mode": "create"}),
            ("read_note", {"project": "alpha", "note": "Roadmap.md"}))
        self.assertTrue(saved["structuredContent"]["applied"])
        self.assertEqual(self.last_mcp_call(), "read_note")
        self.assertIn("tests", ctx["structuredContent"]["context"])
        self.assertEqual(projects["structuredContent"]["total"], 1)
        self.assertEqual(history["structuredContent"]["checkpoints"][0]["completed"], ["parser"])
        self.assertTrue(found["structuredContent"]["results"])
        mark = read["structuredContent"]["sections"]["## Now"]
        updated, stale = self.calls(
            ("update_section", {"project": "alpha", "note": "Roadmap.md", "heading": "## Now", "content": "y",
                                "base_revision": mark}),
            ("update_section", {"project": "alpha", "note": "Roadmap.md", "heading": "## Now", "content": "z",
                                "base_revision": mark}))
        self.assertFalse(updated["isError"])
        self.assertTrue(stale["isError"])
        self.assertIn("changed", stale["content"][0]["text"])

    def test_reading_never_registers_a_project(self):
        alpha = str(self.repo("alpha"))
        result, = self.calls(("get_context", {"path": alpha}))
        self.assertIn("No shared memory", result["structuredContent"]["context"])
        self.assertFalse((self.vault / "Projects").exists() and any((self.vault / "Projects").iterdir()))

    def test_notes_are_redacted_too(self):
        self.save(self.repo("alpha"), completed=["x"])
        self.calls(("write_note", {"project": "alpha", "note": "n.md", "content": f"## A\nkey {FAKE_TOKEN}\n"}))
        read, = self.calls(("read_note", {"project": "alpha", "note": "n.md"}))
        mark = read["structuredContent"]["sections"]["## A"]
        self.calls(("update_section", {"project": "alpha", "note": "n.md", "heading": "## A",
                                       "content": f"again {FAKE_TOKEN}", "base_revision": mark}))
        text = self.note("Projects/alpha/n.md")
        self.assertIn("again [redacted]", text)
        self.assertNotIn(FAKE_TOKEN, text)

    def test_reading_never_creates_a_session(self):
        alpha = str(self.repo("alpha"))
        self.calls(("get_context", {"path": alpha, "agent": "codex"}))
        self.assertEqual(list((self.config.state / "sessions").glob("*.json")), [])

    def test_read_only_mode(self):
        self.save(self.repo("alpha"), completed=["x"])
        listed = self.session([{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}], "--read-only")
        names = {t["name"] for t in listed[0]["result"]["tools"]}
        self.assertNotIn("save_checkpoint", names)
        self.assertNotIn("write_note", names)
        refused, = self.calls(("write_note", {"project": "alpha", "note": "a.md", "content": "x"}), flags=["--read-only"])
        self.assertTrue(refused["isError"])

    def test_restricted_to_one_project(self):
        self.save(self.repo("alpha"), completed=["alpha secret plan"])
        beta = str(self.repo("beta"))
        self.save(beta, completed=["beta"])
        results = self.calls(
            ("get_context", {"project": "alpha"}), ("read_note", {"project": "alpha", "note": "State.md"}),
            ("save_checkpoint", {"path": str(self.root / "alpha"), "agent": "x", "completed": ["y"]}),
            ("search_memory", {"query": "alpha"}), ("list_projects", {}), ("list_sessions", {}),
            flags=["--project", "beta"])
        for refused in results[:3]:
            self.assertTrue(refused["isError"])
        self.assertNotIn("alpha secret", json.dumps(results[3:]))

    def test_bad_input_is_an_error_not_a_crash(self):
        results = self.calls(("read_note", {"project": "nope", "note": "a.md"}), ("write_note", {}),
                             ("list_projects", {"surprise": 1}), ("search_memory", {"query": 5}), ("rm", {}))
        self.assertTrue(all(r["isError"] for r in results))
        replies = self.session(None, raw='not json\n[1]\n{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
                                         + "x" * 1_100_000 + '\n{"jsonrpc":"2.0","id":2,"method":"ping"}\n')
        self.assertEqual([r.get("error", {}).get("code") for r in replies], [-32700, -32600, None, -32600, None])


if __name__ == "__main__":
    unittest.main()
