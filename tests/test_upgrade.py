"""Upgrading over an earlier release, and starting with nothing configured."""
import io
import json
import shutil
import subprocess
import sys
import tarfile
import unittest
from unittest import mock

from helpers import SRC, Sandbox

from leafbaton import installer

REPO = SRC.parent
PREVIOUS = "v0.1.0a1"


def has_previous():
    return subprocess.run(["git", "-C", str(REPO), "rev-parse", "-q", "--verify", f"{PREVIOUS}^{{commit}}"],
                          capture_output=True).returncode == 0


class Unconfigured(Sandbox):
    def test_server_answers_and_explains(self):
        (self.config.dir / "config.json").unlink()
        messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
                    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                    {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
                    {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                     "params": {"name": "list_projects", "arguments": {}}}]
        result = self.cli("mcp", stdin="".join(json.dumps(m) + "\n" for m in messages))
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(replies[0]["result"]["serverInfo"]["name"], "leafbaton")
        self.assertEqual(len(replies[1]["result"]["tools"]), 9)
        self.assertEqual(replies[2]["result"]["resources"], [])
        self.assertTrue(replies[3]["result"]["isError"])
        self.assertIn("leafbaton init", replies[3]["result"]["content"][0]["text"])


class ChangedEntries(Sandbox):
    """What a new version does when its hook command or server entry differs from the installed one."""

    def install_as(self, agent):
        gone = self.tmp / "old-install"  # never created: absolute on every platform, and missing
        with mock.patch.object(installer, "command", lambda: [str(gone / "python"), "-I", str(gone / "_launch.py")]):
            installer.apply(self.config, agent)

    def test_old_entries_are_replaced_not_duplicated(self):
        for agent in ("claude", "codex", "antigravity", "cursor"):
            with self.subTest(agent=agent):
                self.install_as(agent)
                broken = self.cli("doctor", check=False).stdout if agent != "cursor" else ""
                if broken:
                    self.assertIn("BROKEN", broken)
                    self.assertIn("old-install", broken)
                self.cli("setup", "--yes", "--agent", agent)
                everything = "".join(p.read_text(encoding="utf-8") for p in self.home.rglob("*")
                                     if p.is_file() and "backups" not in p.parts)
                self.assertNotIn("old-install", everything)
                if agent == "claude":
                    hooks = json.loads((self.home / ".claude/settings.json").read_text())["hooks"]
                    self.assertEqual({len(v) for v in hooks.values()}, {1})
                self.cli("uninstall", "--agent", agent)

    def test_an_old_entry_the_user_edited_is_not_overwritten(self):
        self.install_as("codex")
        path = self.home / ".codex/hooks.json"
        path.write_text(path.read_text().replace('"timeout": 15', '"timeout": 99'))
        result = self.cli("setup", "--yes", "--agent", "codex", check=False)
        self.assertIn("changed by hand", result.stdout)


@unittest.skipUnless(has_previous(), f"needs the {PREVIOUS} tag")
class FromPreviousRelease(Sandbox):
    def old(self, *args, stdin=""):
        run = subprocess.run([sys.executable, "-m", "leafbaton", *args], input=stdin, text=True, capture_output=True,
                             env={**self.env, "PYTHONPATH": str(self.previous / "src")}, encoding="utf-8", timeout=60)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout

    def test_data_and_configuration_survive(self):
        self.previous = self.tmp / "previous"
        archive = subprocess.run(["git", "-C", str(REPO), "archive", PREVIOUS, "src"], capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
            tar.extractall(self.previous)
        alpha = self.repo("alpha")
        (self.home / ".codex").mkdir()
        (self.home / ".codex/config.toml").write_text('model = "mine"\n')
        self.old("setup", "--yes", "--agent", "claude", "--agent", "codex")
        for agent, step in (("claude", "one"), ("codex", "two")):
            self.old("checkpoint", stdin=json.dumps(
                {"path": str(alpha), "agent": agent, "session_id": agent, "completed": [step], "next_action": step}))
        self.old("hook", "claude", stdin=json.dumps(
            {"hook_event_name": "PostToolUse", "session_id": "claude", "cwd": str(alpha), "tool_name": "Edit",
             "tool_use_id": "t", "tool_input": {"file_path": "spooled.py"}}))
        overview = self.vault / "Projects/alpha/Overview.md"
        overview.write_text(overview.read_text() + "my own note\n")
        state = self.vault / "Projects/alpha/State.md"
        state.write_text(state.read_text().replace("- one", "- one, corrected by hand"))
        (self.config.state / "queue/1-old.json").write_text(json.dumps(
            {"project": "alpha", "agent": "codex", "sid": "codex", "based_on": None,
             "at": "2026-01-01T00:00:00+00:00", "checkpoint": {"completed": ["queued before upgrade"]}}))
        before = self.state("alpha")
        shutil.rmtree(self.previous)  # from here on only the new code exists

        self.cli("setup", "--yes", "--agent", "claude", "--agent", "codex")
        self.cli("sync")
        after = self.state("alpha")
        self.assertEqual(after["completed"], ["one", "two", "queued before upgrade"])
        self.assertEqual(after["history"][:2], before["history"])
        self.assertIn("my own note", overview.read_text())
        self.assertIn("corrected by hand", state.read_text())
        context = self.cli("context", str(alpha)).stdout
        self.assertIn(f"Next action: {after['next_action']}", context)
        self.hook("claude", "Stop", alpha, "claude")
        self.assertIn("spooled.py", json.dumps([json.loads(p.read_text()) for p in
                                                (self.config.state / "sessions").glob("*.json")]))
        hooks = json.loads((self.home / ".claude/settings.json").read_text())["hooks"]
        self.assertEqual({k: len(v) for k, v in hooks.items()}, dict.fromkeys(hooks, 1))
        self.assertIn('model = "mine"', (self.home / ".codex/config.toml").read_text())
        out = self.cli("doctor").stdout
        self.assertNotIn("BROKEN", out)
        self.assertNotIn("INCOMPLETE", out)
        self.cli("uninstall", "--all")
        self.assertNotIn("leafbaton", (self.home / ".codex/config.toml").read_text())
        self.assertEqual(self.state("alpha")["completed"], after["completed"])


if __name__ == "__main__":
    unittest.main()
