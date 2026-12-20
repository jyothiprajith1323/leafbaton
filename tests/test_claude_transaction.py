"""Failure injection at the Claude CLI boundary, using a synthetic home."""
import json
import subprocess
from unittest import mock

from helpers import Sandbox

from leafbaton import installer


class ClaudeTransaction(Sandbox):
    def setUp(self):
        super().setUp()
        self.path = self.home / ".claude.json"
        with mock.patch.object(installer.shutil, "which", return_value=None), \
                mock.patch.object(installer, "command", return_value=["old python", "-I", "old launch.py"]):
            installer.apply(self.config, "claude")
        manifest = installer.manifest_path(self.config)
        self.old = {"type": "stdio", "command": "old python", "args": ["-I", "old launch.py", "mcp"],
                    "env": {"CUSTOM": "old value"}, "extra": {"keep": True}}
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        previous["claude"][str(self.path)]["entries"][0]["value"] = self.old
        manifest.write_text(json.dumps(previous), encoding="utf-8")
        self.manifest = manifest
        self.old_manifest = manifest.read_bytes()
        self.other = {"mcpServers": {"unrelated": {"command": "theirs"}}, "theme": "dark"}
        self.save_entry(self.old)
        self.edits = installer.plan("claude", self.config)
        self.wanted = self.edits[0].entries[0]["value"]
        self.actions = []
        self.calls = []
        self.patch(installer.shutil, "which", return_value="claude")
        self.patch(installer.subprocess, "run", side_effect=self.run_claude)

    def patch(self, obj, attr, **kwargs):
        patch = mock.patch.object(obj, attr, **kwargs)
        self.addCleanup(patch.stop)
        return patch.start()

    def save_entry(self, entry, **fields):
        data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else self.other
        data = {**data, "mcpServers": dict(data["mcpServers"]), **fields}
        if entry is None:
            data["mcpServers"].pop("leafbaton", None)
        else:
            data["mcpServers"]["leafbaton"] = entry
        self.path.write_text(json.dumps(data), encoding="utf-8")

    def read_entry(self):
        return json.loads(self.path.read_text(encoding="utf-8"))["mcpServers"].get("leafbaton")

    def run_claude(self, command, **kwargs):
        op = command[2]
        self.calls.append(op)
        action = self.actions.pop(0) if self.actions else "ok"
        if action in ("ok", "timeout-after"):
            self.save_entry(self.wanted if op == "add" else None)
        elif action == "concurrent-unrelated":
            self.save_entry(None, theme="light")
        elif action == "concurrent-entry":
            self.save_entry({"command": "user edit"})
        if action == "timeout-after":
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        return subprocess.CompletedProcess(command, 0 if action == "ok" else 1, "", "failure")

    def apply(self):
        return installer.apply(self.config, "claude", self.edits)

    def failure(self, message):
        with self.assertRaisesRegex(installer.Refused, message) as caught:
            self.apply()
        return str(caught.exception)

    def assert_restored(self):
        self.assertEqual(self.read_entry(), self.old)
        self.assertEqual(self.manifest.read_bytes(), self.old_manifest)

    def test_successful_replacement(self):
        self.apply()
        self.assertEqual(self.calls, ["remove", "add"])
        self.assertEqual(self.read_entry(), self.wanted)
        self.assertNotEqual(self.manifest.read_bytes(), self.old_manifest)

    def test_removal_failure(self):
        self.actions = ["fail"]
        self.failure("remove.*failed")
        self.assertEqual(self.calls, ["remove"])
        self.assert_restored()

    def test_removal_timeout_after_mutation(self):
        self.actions = ["timeout-after"]
        self.failure("remove.*timed out")
        self.assert_restored()

    def test_addition_failure(self):
        self.actions = ["ok", "fail"]
        self.failure("add.*failed")
        self.assert_restored()

    def test_addition_timeout_after_mutation(self):
        self.actions = ["ok", "timeout-after"]
        self.failure("add.*timed out")
        self.assert_restored()

    def test_rollback_failure_reports_backup_and_updates_manifest(self):
        self.actions = ["ok", "fail"]
        atomic = installer.atomic

        def write(path, *args, **kwargs):
            if path == self.path:
                raise PermissionError("synthetic")
            return atomic(path, *args, **kwargs)

        self.patch(installer, "atomic", side_effect=write)
        failure = self.failure("(?s)rollback failed.*setup-backups")
        self.assertIsNone(self.read_entry())
        self.assertNotIn(str(self.path), json.loads(self.manifest.read_text(encoding="utf-8"))["claude"])
        backup_map, = [p for p in (self.config.state / "setup-backups").glob("*/files.json")
                       if str(p.parent) in failure]
        snapshot = json.loads(backup_map.read_text(encoding="utf-8"))[str(self.path)]
        data = json.loads((backup_map.parent / snapshot).read_text(encoding="utf-8"))
        self.assertEqual(data["mcpServers"]["leafbaton"], self.old)

    def test_concurrent_unrelated_edit_survives_rollback(self):
        self.actions = ["ok", "concurrent-unrelated"]
        self.failure("add.*failed")
        self.assert_restored()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["theme"], "light")

    def test_concurrent_registration_is_left_in_place(self):
        self.actions = ["ok", "concurrent-entry"]
        self.failure("rollback failed")
        self.assertEqual(self.read_entry(), {"command": "user edit"})

    def test_concurrent_edit_before_removal_refuses_to_touch_claude(self):
        self.save_entry({"command": "user edit"})
        self.failure("changed")
        self.assertEqual(self.calls, [])
        self.assertEqual(self.read_entry(), {"command": "user edit"})

    def test_failure_after_partially_applying_multiple_files(self):
        instructions = self.home / ".claude/CLAUDE.md"
        settings = self.home / ".claude/settings.json"
        before = settings.read_bytes()
        instructions.unlink()
        self.edits = installer.plan("claude", self.config)
        atomic = installer.atomic

        def write(path, *args, **kwargs):
            if path == instructions:
                raise PermissionError("synthetic")
            return atomic(path, *args, **kwargs)

        self.patch(installer, "atomic", side_effect=write)
        self.failure("CLAUDE.md")
        self.assert_restored()
        self.assertEqual(settings.read_bytes(), before)
        self.assertFalse(instructions.exists())

    def test_concurrent_edit_during_durable_rollback_is_not_overwritten(self):
        self.actions = ["ok", "fail"]
        replace = installer.os.replace

        def edit_before_guard(path, text, *args, **kwargs):
            if path == self.path:
                guard = kwargs["guard"]

                def concurrent():
                    self.save_entry({"command": "user edit"}, theme="light")
                    guard()

                kwargs["guard"] = concurrent
            return atomic(path, text, *args, **kwargs)

        atomic = installer.atomic
        self.patch(installer, "atomic", side_effect=edit_before_guard)
        with mock.patch.object(installer.os, "replace", wraps=replace) as publish:
            self.failure("rollback failed")
        self.assertNotIn(self.path, [call.args[1] for call in publish.call_args_list])
        self.assertEqual(self.read_entry(), {"command": "user edit"})

    def test_failed_manifest_write_rolls_back_configuration(self):
        before = {edit.path: edit.before for edit in self.edits}
        atomic = installer.atomic

        def write(path, *args, **kwargs):
            if path == self.manifest:
                raise PermissionError("synthetic")
            return atomic(path, *args, **kwargs)

        self.patch(installer, "atomic", side_effect=write)
        self.failure("PermissionError")
        self.assert_restored()
        for path, original in before.items():
            if path != self.path:
                self.assertEqual(installer.read_text(path), original)
