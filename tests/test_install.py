import json
import unittest

from helpers import Sandbox

from leafbaton import installer

AGENTS = ["claude", "codex", "antigravity", "gemini", "opencode", "cursor", "vscode", "claude-desktop"]


class Install(Sandbox):
    def snapshot(self):
        """Every file in the throwaway home, except what the `claude` command keeps for itself."""
        found = {p.relative_to(self.home).as_posix(): p for p in self.home.rglob("*") if p.is_file()}
        ours = lambda name: not name.startswith((".claude/backups/", ".claude/debug/", ".cache/", ".local/"))
        return {name: p.read_text(encoding="utf-8") for name, p in found.items() if ours(name)}

    def seed(self):
        files = {".claude.json": {"numStartups": 3, "mcpServers": {"other": {"command": "x"}}},
                 ".claude/settings.json": {"theme": "dark", "hooks": {"Stop": [{"hooks": [{"type": "command",
                                                                                         "command": "mine"}]}]}},
                 ".gemini/config/hooks.json": {"mine": {"Stop": []}}}
        for name, data in files.items():
            (self.home / name).parent.mkdir(parents=True, exist_ok=True)
            (self.home / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        (self.home / ".codex").mkdir()
        (self.home / ".codex/config.toml").write_text('model = "m"\n\n[mcp_servers.other]\ncommand = "x"\n')
        (self.home / ".codex/AGENTS.md").write_text("# My rules\n")

    def test_dry_run_writes_nothing(self):
        self.seed()
        before = self.snapshot()
        out = self.cli("setup", "--dry-run", *sum((["--agent", a] for a in AGENTS), [])).stdout
        self.assertIn("leafbaton", out)
        self.assertEqual(self.snapshot(), before)

    def test_install_preserves_then_uninstall_restores_exactly(self):
        self.seed()
        before = self.snapshot()
        flags = sum((["--agent", a] for a in AGENTS), [])
        out = self.cli("setup", "--yes", *flags).stdout
        self.assertIn("MCP server check: ok, 9 tools", out)
        after = self.snapshot()
        settings = json.loads(after[".claude/settings.json"])
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(len(settings["hooks"]["Stop"]), 2)
        self.assertEqual(set(json.loads(after[".claude.json"])["mcpServers"]), {"other", "leafbaton"})
        self.assertIn("[mcp_servers.other]", after[".codex/config.toml"])
        self.assertIn("# My rules", after[".codex/AGENTS.md"])
        self.cli("setup", "--yes", *flags)  # idempotent
        self.assertEqual(self.snapshot(), after)
        self.cli("uninstall", "--all")
        restored = self.snapshot()
        self.assertEqual(set(restored), set(before))
        for name in before:
            if name == ".claude.json":  # `claude mcp` adds bookkeeping keys of its own
                restored_data, original = json.loads(restored[name]), json.loads(before[name])
                self.assertEqual(restored_data["mcpServers"], original["mcpServers"])
                self.assertEqual(restored_data["numStartups"], original["numStartups"])
            elif name.endswith(".json"):
                self.assertEqual(json.loads(restored[name]), json.loads(before[name]), name)
            else:
                self.assertEqual(restored[name], before[name], name)
        self.cli("setup", "--yes", *flags)  # reinstall
        self.assertEqual(self.snapshot().keys(), after.keys())

    def test_doctor_notices_a_removed_entry(self):
        self.cli("setup", "--yes", "--agent", "claude")
        self.assertIn("configured by setup    yes", self.cli("doctor").stdout)
        (self.home / ".claude.json").write_text("{}")
        out = self.cli("doctor", check=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn("INCOMPLETE", out.stdout)

    def test_uninstall_keeps_entries_the_user_changed(self):
        self.cli("setup", "--yes", "--agent", "claude")
        path = self.home / ".claude.json"
        data = json.loads(path.read_text())
        data["mcpServers"]["leafbaton"]["args"].append("--read-only")
        path.write_text(json.dumps(data))
        out = self.cli("uninstall", "--agent", "claude").stdout
        self.assertIn("left in place", out)
        self.assertIn("--read-only", path.read_text())

    def test_refuses_to_overwrite_what_it_cannot_parse_or_own(self):
        (self.home / ".cursor").mkdir()
        (self.home / ".cursor/mcp.json").write_text('{ // comment\n "mcpServers": {} }')
        (self.home / ".gemini").mkdir()
        (self.home / ".gemini/settings.json").write_text('{"mcpServers": {"leafbaton": {"command": "theirs"}}}')
        before = self.snapshot()
        result = self.cli("setup", "--yes", "--agent", "cursor", "--agent", "gemini", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("skipped"), 2)
        self.assertEqual(self.snapshot(), before)

    def test_opencode_shape_follows_the_existing_file(self):
        path = self.home / ".config/opencode/opencode.json"
        path.parent.mkdir(parents=True)
        for seed, expect_v2 in (({"mcp": {"o": {"type": "local", "command": ["x"]}}}, False), ({}, True)):
            path.write_text(json.dumps(seed))
            self.cli("setup", "--yes", "--agent", "opencode")
            mcp = json.loads(path.read_text())["mcp"]
            self.assertEqual("servers" in mcp, expect_v2)
            self.cli("uninstall", "--agent", "opencode")
            self.assertEqual(json.loads(path.read_text()), seed)

    def test_hook_commands_are_isolated_from_the_project(self):
        self.assertEqual(installer.command()[1], "-I")


if __name__ == "__main__":
    unittest.main()
