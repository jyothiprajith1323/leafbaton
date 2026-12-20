"""The verifier for real models, exercised without any model."""
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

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

    def test_every_agent_can_be_verified(self):
        for agent, hook_agent, event in (("codex", "codex", "SessionStart"), ("antigravity", "agy", "PreInvocation")):
            folder = live_verify.prepare(agent, self.tmp / agent)
            phrase = re.search(r"phrase is: (.+)", (folder / "vault/Projects/verify-demo/Agent Handoff.md")
                               .read_text(encoding="utf-8"))[1]
            self.env.clear()
            self.env.update(live_verify.environment(folder / "home"))
            first = {"invocationNum": 0} if agent == "antigravity" else {}  # agy gets context on its first call only
            self.hook(hook_agent, event, folder / "projects/verify-demo", "live", **first)
            self.assertTrue(live_verify.check(folder, phrase)["verdict"].startswith("VERIFIED"), agent)

    def test_real_configuration_cannot_leak_in(self):
        real = dict.fromkeys(("CLAUDE_CONFIG_DIR", "CODEX_HOME", "ANTHROPIC_API_KEY", "XDG_STATE_HOME"), "/real")
        with mock.patch.dict(os.environ, real):
            env = live_verify.environment(Path("/throwaway"))
        self.assertFalse(set(real) & set(env))
        for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
            self.assertIn(Path("/throwaway"), [Path(env[name]), *Path(env[name]).parents], name)


if __name__ == "__main__":
    unittest.main()
