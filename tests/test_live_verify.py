"""The verifier for real models, exercised without any model."""
import json
import re
import sys
import unittest
from pathlib import Path

from helpers import SRC, Sandbox

sys.path.insert(0, str(SRC.parent / "scripts"))
import live_verify  # noqa: E402


class Verifier(Sandbox):
    def test_phrase_is_vault_only_and_verdicts_follow_the_evidence(self):
        folder = live_verify.prepare("claude", self.tmp / "live")
        note = folder / "vault/Projects/verify-demo/Agent Handoff.md"
        phrase = re.search(r"verification phrase is: (.+)", note.read_text(encoding="utf-8"))[1]
        holders = [p for p in folder.rglob("*") if p.is_file() and phrase in p.read_text(errors="ignore")]
        self.assertEqual(holders, [note])
        self.assertNotIn(phrase, live_verify.steps("claude", folder))
        answer = f"The phrase is: **{phrase}**."
        self.assertTrue(live_verify.check(folder, answer)["verdict"].startswith("INCONCLUSIVE"))
        env = live_verify.environment(folder / "home")
        self.env.clear()
        self.env.update(env)
        project = folder / "projects/verify-demo"
        context = self.hook("claude", "SessionStart", project, "live")
        self.assertIn(phrase, context)
        self.assertTrue(live_verify.check(folder, answer)["verdict"].startswith("VERIFIED"))
        self.assertTrue(live_verify.check(folder, "I have no phrase")["verdict"].startswith("NOT VERIFIED"))
        self.assertEqual(json.loads((folder / "result.json").read_text())["kind"], "real model")

    def test_real_configuration_cannot_leak_in(self):
        import os

        os.environ.update(CLAUDE_CONFIG_DIR="/real", CODEX_HOME="/real", ANTHROPIC_API_KEY="k", XDG_STATE_HOME="/real")
        env = live_verify.environment(Path("/throwaway"))
        self.assertFalse({"CLAUDE_CONFIG_DIR", "CODEX_HOME", "ANTHROPIC_API_KEY", "XDG_STATE_HOME"} & set(env))
        self.assertEqual(env["HOME"], "/throwaway")


if __name__ == "__main__":
    unittest.main()
