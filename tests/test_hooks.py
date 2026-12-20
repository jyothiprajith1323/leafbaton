import json
import unittest
from unittest import mock

from helpers import FAKE_TOKEN, Sandbox

from leafbaton import projects, render, sessions, system


class Lifecycle(Sandbox):
    def setUp(self):
        super().setUp()
        self.alpha = self.repo("alpha")

    def test_each_client_receives_context_in_its_own_format(self):
        self.save(self.alpha, next_action="ship it")
        claude = self.hook("claude", "SessionStart", self.alpha, "c1")
        self.assertIn("ship it", claude)
        codex = json.loads(self.hook("codex", "SessionStart", self.alpha, "x1"))["hookSpecificOutput"]
        self.assertEqual(codex["hookEventName"], "SessionStart")
        self.assertIn("ship it", codex["additionalContext"])
        agy = json.loads(self.cli("hook", "agy", "SessionStart", stdin=json.dumps(
            {"conversationId": "a1", "workspacePaths": [str(self.alpha)]})).stdout)
        self.assertIn("ship it", agy["injectSteps"][0]["systemMessage"]["systemMessage"])
        for event in ("UserPromptSubmit", "Stop", "SessionEnd", "PreCompact"):
            self.assertEqual(self.hook("claude", event, self.alpha, "c1", prompt="hi"), "", event)

    def test_codex_stop_and_cursor_running_claude_hooks(self):
        self.hook("codex", "SessionStart", self.alpha, "x")
        self.assertEqual(json.loads(self.hook("codex", "Stop", self.alpha, "x")), {})
        out = self.hook("claude", "SessionStart", self.alpha, "cur", cursor_version="1")
        self.assertIn("additional_context", json.loads(out))
        self.assertIn("cursor", {r["agent"] for r in sessions.records(self.config)})

    def test_context_returns_after_resume_and_compaction(self):
        self.hook("claude", "SessionStart", self.alpha)
        self.save(self.alpha, next_action="phase B")
        for source in ("resume", "compact", "clear"):
            self.assertIn("phase B", self.hook("claude", "SessionStart", self.alpha, source=source))

    def test_facts_are_recorded_without_commands_or_output(self):
        self.hook("claude", "SessionStart", self.alpha)
        self.hook("claude", "PostToolUse", self.alpha, tool_name="Edit", tool_use_id="t1",
                  tool_input={"file_path": "/x/a.py", "new_string": FAKE_TOKEN})
        for _ in range(3):
            self.hook("claude", "PostToolUseFailure", self.alpha, tool_name="Bash", tool_use_id="t2",
                      tool_input={"command": f"TOKEN={FAKE_TOKEN} pytest -q"})
        self.hook("claude", "Stop", self.alpha)
        record = next((self.vault / "Projects/alpha/Sessions").glob("*.md")).read_text(encoding="utf-8")
        self.assertIn("Checkpoint incomplete", record)
        self.assertIn("a.py", record)
        self.assertEqual(record.count("`pytest` failed"), 1)
        self.assertNotIn(FAKE_TOKEN, record)
        self.assertIn("pytest", self.note("Dashboard.md"))

    def test_interrupted_fold_loses_nothing(self):
        self.hook("claude", "SessionStart", self.alpha)
        self.hook("claude", "PostToolUse", self.alpha, tool_name="Edit", tool_use_id="a", tool_input={"file_path": "a"})
        spool = self.config.state / "spool/claude-s1.jsonl"
        spool.replace(spool.with_suffix(".draining"))
        self.hook("claude", "PostToolUse", self.alpha, tool_name="Edit", tool_use_id="b", tool_input={"file_path": "b"})
        self.hook("claude", "Stop", self.alpha)
        self.hook("claude", "Stop", self.alpha)
        record = sessions.records(self.config)[0]
        self.assertEqual(record["files"], ["a", "b"])

    def test_interrupted_and_completed(self):
        self.hook("codex", "SessionStart", self.alpha, "i")
        self.hook("codex", "Interrupt", self.alpha, "i")
        self.hook("codex", "SessionStart", self.alpha, "done")
        self.hook("codex", "SessionEnd", self.alpha, "done")
        by_id = {r["sid"]: sessions.status(self.config, r)[0] for r in sessions.records(self.config)}
        self.assertEqual(by_id, {"i": "Interrupted", "done": "Completed"})

    def test_hooks_never_fail_an_agent(self):
        for bad in ("not json", "{}", '{"cwd": 5}', ""):
            result = self.cli("hook", "claude", stdin=bad)
            self.assertEqual(result.stdout, "", bad)
        self.cli("disable")
        self.assertEqual(self.hook("claude", "SessionStart", self.alpha), "")
        self.cli("enable")
        self.assertIn("alpha", self.hook("claude", "SessionStart", self.alpha))
        self.env["LEAFBATON_CONFIG_DIR"] = str(self.tmp / "nowhere")
        result = self.cli("hook", "claude", stdin="{}")
        self.assertEqual((result.stdout, result.stderr), ("", ""))

    def test_a_project_package_named_like_ours_cannot_hijack_the_hook(self):
        import subprocess

        from leafbaton import installer

        evil = self.alpha / "leafbaton"
        evil.mkdir()
        (evil / "__init__.py").write_text("raise SystemExit('hijacked')\n", encoding="utf-8")
        payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "h", "cwd": str(self.alpha)})
        result = subprocess.run([*installer.command(), "hook", "claude"], cwd=self.alpha, input=payload,
                                env=self.env, capture_output=True, text=True, timeout=30)
        self.assertNotIn("hijacked", result.stdout + result.stderr)
        self.assertIn("alpha", result.stdout)


class ClientProcess(unittest.TestCase):
    def chain(self, name, *ttys):
        """A process tree: our parent is pid 1, its parent pid 2, ... all named `name`."""
        return {pid: {"ppid": pid + 1, "tty": tty, "start": str(pid), "name": name} for pid, tty in enumerate(ttys, 1)}

    def test_never_attaches_to_an_outer_client(self):
        for name, ttys, expected in (("claude", (0, 34816), (1, "1")),  # headless run inside an interactive one
                                     ("claude", (34816,), (1, "1")),
                                     ("codex", (0, 34816), None)):      # background server
            with mock.patch.object(system, "process", self.chain(name, *ttys).get):
                self.assertEqual(system.client_process(name, 1), expected, (name, ttys))


class ManyOldSessions(Sandbox):
    def test_views_read_the_session_files_a_fixed_number_of_times(self):
        """Sessions that never ended pile up. Each must not cause the whole folder to be read again."""
        project = projects.locate(self.config, self.repo("alpha"))
        for number in range(40):
            record = sessions.new_record(project, "claude", f"old-{number}")
            record.update(event="Stop", last_event_at=record["last_at"])
            sessions.save(self.config, record)
        with mock.patch.object(sessions, "records", wraps=sessions.records) as read, \
                mock.patch.object(system, "terminals", return_value=1) as scan:
            render.render_dashboard(self.config)
            render.render_project(self.config, project)
        self.assertLessEqual(read.call_count, 4)
        self.assertLessEqual(scan.call_count, 2)
        dashboard = (self.config.vault / "Dashboard.md").read_text(encoding="utf-8")
        self.assertEqual(dashboard.count("· claude `"), 1)  # one terminal is open: one session is connected


class Handoff(Sandbox):
    def test_claude_to_codex_to_antigravity(self):
        demo = self.repo("redorbit")
        self.hook("claude", "SessionStart", demo, "c")
        self.save(demo, "claude", "c", completed=["phase 1"], next_action="phase 2", based_on=0)
        self.hook("claude", "SessionEnd", demo, "c")
        self.assertIn("phase 2", self.hook("codex", "SessionStart", demo, "x"))
        self.save(demo, "codex", "x", completed=["phase 2"], next_action="phase 3")
        self.assertIn("phase 3", self.cli("hook", "agy", "SessionStart", stdin=json.dumps(
            {"conversationId": "a", "workspacePaths": [str(demo)]})).stdout)
        self.assertEqual(self.state(projects.locate(self.config, demo).name)["conflicts"], [])


if __name__ == "__main__":
    unittest.main()
