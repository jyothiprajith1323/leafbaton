"""Exercise the interactive verifier without a model or real authentication."""
import json
import os
import re
import shlex
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import SRC, Sandbox

sys.path.insert(0, str(SRC.parent / "scripts"))
import live_verify  # noqa: E402

from leafbaton import config, mcp  # noqa: E402

INHERITED = ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
             "LEAFBATON_CONFIG_DIR", "LEAFBATON_VAULT", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
             "GIT_CONFIG_GLOBAL", "SSH_AUTH_SOCK", "DBUS_SESSION_BUS_ADDRESS", "PYTHONPATH", "AWS_PROFILE",
             "ANTIGRAVITY_HOME", "HTTP_PROXY", "BROWSER", "TMPDIR")


@unittest.skipIf(os.name == "nt", "the interactive verifier uses Unix launch commands")
class Verifier(Sandbox):
    def prepare(self):
        # The fake client is executed by the actual generated command. It takes no arguments.
        bindir = self.tmp / "synthetic bin"
        bindir.mkdir()
        client = bindir / "codex"
        client.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} -I -c " + shlex.quote(
            "import json, os; from pathlib import Path; "
            "Path('observed.json').write_text(json.dumps(dict(cwd=os.getcwd(), env=dict(os.environ))))") + "\n", encoding="utf-8")
        client.chmod(0o700)
        os.environ["PATH"] = str(bindir) + os.pathsep + os.environ["PATH"]
        os.environ.update(dict.fromkeys(INHERITED, str(self.tmp / "personal $' config")))
        return live_verify.prepare("codex", self.tmp / "live ' & $ config")

    def launch(self, folder):
        command = next(line.strip() for line in live_verify.steps("codex", folder).splitlines() if " launch " in line)
        subprocess.run(command, shell=True, check=True, timeout=60)
        return json.loads((folder / "projects/verify-demo/observed.json").read_text(encoding="utf-8"))

    def phrase(self, folder):
        note = folder / "vault/Projects/verify-demo/Agent Handoff.md"
        return re.search(r"verification phrase is: (.+)", note.read_text(encoding="utf-8"))[1]

    def start_hook(self, folder, env):
        self.env.clear()
        self.env.update(env)
        self.env["PYTHONPATH"] = str(SRC)  # only the test helper uses python -m
        return self.hook("codex", "SessionStart", folder / "projects/verify-demo", "live")

    def test_actual_printed_launch_uses_sanitized_environment(self):
        folder = self.prepare()
        observed = self.launch(folder)
        env = observed["env"]
        self.assertFalse(set(INHERITED) & set(env) - {"TMPDIR", "XDG_DATA_HOME"})
        for name in ("TMPDIR", "XDG_DATA_HOME"):
            self.assertIn(folder / "home", Path(env[name]).parents)
        self.assertEqual(Path(env["HOME"]), folder / "home")
        self.assertEqual(Path(observed["cwd"]), folder / "projects/verify-demo")
        self.assertFalse((self.tmp / "personal $' config").exists())
        self.assertIn('cli_auth_credentials_store = "file"',
                      (folder / "home/.codex/config.toml").read_text(encoding="utf-8"))
        hooks = json.loads((folder / "home/.codex/hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertNotIn("matcher", hooks["PostToolUse"][0])

    def test_hook_output_does_not_prove_context_delivery(self):
        folder = self.prepare()
        env = self.launch(folder)["env"]
        phrase = self.phrase(folder)
        self.assertIn(phrase, self.start_hook(folder, env))
        result = live_verify.check(folder, phrase)
        self.assertTrue(result["verdict"].startswith("INCONCLUSIVE"))
        self.assertTrue(result["startup_hook_ran"])
        self.assertTrue(result["context_generated"])
        self.assertTrue(result["context_emitted"])
        self.assertIsNone(result["context_delivered"])
        self.assertFalse(result["automatic_retrieval_verified"])
        self.assertFalse(result["mcp_tool_called"])
        self.assertTrue(live_verify.check(folder, "nothing")["verdict"].startswith("NOT VERIFIED"))

    def test_read_note_get_context_and_resource_reads_without_agent(self):
        folder = self.prepare()
        env = self.launch(folder)["env"]
        phrase = self.phrase(folder)
        self.start_hook(folder, env)
        requests = [
            ("tools/call", {"name": "read_note", "arguments": {"project": "verify-demo", "note": "Agent Handoff.md"}}),
            ("tools/call", {"name": "get_context", "arguments": {"project": "verify-demo"}}),
            ("resources/read", {"uri": "leafbaton://project/verify-demo/state"}),
        ]
        with patch.dict(os.environ, env, clear=True):
            settings = config.load()
            server = mcp.Server(settings)
            for method, params in requests:
                response = server.handle({"id": 1, "method": method, "params": params})
                self.assertFalse(response["result"].get("isError"))
                if method == "tools/call":
                    self.assertIn(phrase, json.dumps(response))
                    result = live_verify.check(folder, phrase)
                    self.assertTrue(result["mcp_tool_called"])
                    self.assertIn(params["name"], result["mcp_tools"])
                    self.assertTrue(result["verdict"].startswith("INCONCLUSIVE"))
            result = live_verify.check(folder, phrase)
            self.assertTrue(result["mcp_resource_read"])
            self.assertNotIn(phrase, json.dumps(result))
            for path in (settings.state / "runtime").glob("*.json"):
                self.assertNotIn(phrase, path.read_text(encoding="utf-8"))

    def test_stale_evidence_and_answers_are_ignored_in_next_session(self):
        folder = self.prepare()
        first = self.launch(folder)["env"]
        old_phrase = self.phrase(folder)
        self.start_hook(folder, first)
        self.assertTrue(live_verify.check(folder, old_phrase)["startup_hook_ran"])
        second = self.launch(folder)["env"]
        new_phrase = self.phrase(folder)
        self.assertNotEqual(old_phrase, new_phrase)
        self.start_hook(folder, first)  # a late event by a process from the previous run
        stale = live_verify.check(folder, old_phrase)
        self.assertFalse(stale["phrase_matched"])
        self.assertFalse(stale["startup_hook_ran"])
        self.start_hook(folder, second)
        current = live_verify.check(folder, new_phrase)
        self.assertTrue(current["startup_hook_ran"])
        self.assertTrue(current["verdict"].startswith("INCONCLUSIVE"))

    def test_read_only_calls_do_not_write_evidence(self):
        folder = self.prepare()
        env = self.launch(folder)["env"]
        with patch.dict(os.environ, env, clear=True):
            settings = config.load()
            before = set(settings.state.rglob("*"))
            server = mcp.Server(settings, read_only=True)
            for method, params in [
                ("tools/call", {"name": "get_context", "arguments": {"project": "verify-demo"}}),
                ("tools/call", {"name": "read_note", "arguments": {"project": "verify-demo", "note": "State.md"}}),
                ("resources/read", {"uri": "leafbaton://project/verify-demo/state"}),
            ]:
                response = server.handle({"id": 1, "method": method, "params": params})
                self.assertFalse(response["result"].get("isError"))
            self.assertEqual(set(settings.state.rglob("*")), before)

    def test_observed_client_tool_is_an_alternative_path(self):
        folder = self.prepare()
        env = self.launch(folder)["env"]
        self.start_hook(folder, env)
        self.hook("codex", "PostToolUse", folder / "projects/verify-demo", "live",
                  tool_name="Read", tool_input={"file_path": "private synthetic argument"})
        result = live_verify.check(folder, self.phrase(folder))
        self.assertTrue(result["client_tool_observed"])
        self.assertIn("possible alternative retrieval path", result["verdict"])
        self.assertNotIn("private synthetic argument", json.dumps(result))
