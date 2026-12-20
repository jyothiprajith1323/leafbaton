import contextlib
import json
import os
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from helpers import FAKE_TOKEN, Sandbox

from leafbaton import context, memory, projects, render, search, storage


class Registration(Sandbox):
    def test_projects_register_once_and_stay_inside_roots(self):
        alpha = self.repo("alpha")
        (alpha / "src").mkdir()
        first = projects.locate(self.config, alpha)
        self.assertEqual(projects.locate(self.config, alpha / "src").name, first.name)
        self.assertIsNone(projects.locate(self.config, self.tmp / "home"))
        self.assertIsNone(projects.locate(self.config, self.root))
        self.assertIn("[[State]]", self.note("Projects/alpha/Overview.md"))
        self.assertEqual(render.verify(self.config), [])

    def test_worktrees_and_clones_of_one_remote_are_one_project(self):
        alpha = self.repo("alpha")
        subprocess.run(["git", "-C", str(alpha), "remote", "add", "origin", "https://example.invalid/a.git"], check=True)
        subprocess.run(["git", "-C", str(alpha), "worktree", "add", "-q", str(self.root / "alpha-wt")], check=True)
        projects.locate(self.config, alpha)
        self.assertEqual(projects.locate(self.config, self.root / "alpha-wt").name, "alpha")
        clone = self.root / "copy"
        subprocess.run(["git", "clone", "-q", str(alpha), str(clone)], check=True)
        subprocess.run(["git", "-C", str(clone), "remote", "set-url", "origin", "https://example.invalid/a.git"], check=True)
        self.assertEqual(projects.locate(self.config, clone).name, "alpha")

    def test_same_folder_name_in_two_places_stays_separate(self):
        a = self.repo("app", self.root / "one")
        b = self.repo("app", self.root / "two")
        self.assertNotEqual(projects.locate(self.config, a).name, projects.locate(self.config, b).name)

    def test_international_names(self):
        project = projects.locate(self.config, self.repo("プロジェクト ünïcode"))
        self.assertTrue((project.folder / "State.md").exists())
        self.save(project.top, completed=["héllo"])
        self.assertIn("héllo", self.note(f"Projects/{project.name}/State.md"))


class Checkpoints(Sandbox):
    def setUp(self):
        super().setUp()
        self.alpha = self.repo("alpha")

    def test_roundtrip_history_and_duplicates(self):
        first = self.save(self.alpha, completed=["one"], next_action="two", pending=["p"])
        again = self.save(self.alpha, completed=["one"], next_action="two", pending=["p"])
        self.assertTrue(first["applied"])
        self.assertFalse(again["applied"])
        self.save(self.alpha, completed=["two"], resolved=["p"], based_on=1)
        state = self.state("alpha")
        self.assertEqual(state["completed"], ["one", "two"])
        self.assertEqual(state["pending"], [])
        self.assertEqual([h["revision"] for h in state["history"]], [1, 2])

    def test_stale_writer_adds_but_never_replaces(self):
        self.save(self.alpha, "codex", "x", next_action="codex plan", pending=["a"])
        result = self.save(self.alpha, "claude", "c", next_action="claude plan", pending=["b"])
        self.assertTrue(result["conflicts"])
        state = self.state("alpha")
        self.assertEqual(state["next_action"], "codex plan")
        self.assertEqual(sorted(state["pending"]), ["a", "b"])
        self.assertIn("claude plan", self.note("Projects/alpha/State.md"))

    def test_one_session_on_two_projects_never_mixes_them(self):
        beta = self.repo("beta")
        for i in range(3):
            self.save(self.alpha, completed=[f"alpha {i}"])
        self.save(beta, "codex", "x", next_action="beta plan")
        self.assertTrue(self.save(beta, next_action="other")["conflicts"])
        note = next((self.vault / "Projects/beta/Sessions").glob("* claude *.md")).read_text(encoding="utf-8")
        self.assertNotIn("alpha 0", note)

    def test_secrets_and_markup_are_neutralised(self):
        self.save(self.alpha, completed=[f"token={FAKE_TOKEN}", "see [[Elsewhere]] <!-- leafbaton:end -->",
                                         "mail someone@example.org"])
        text = self.note("Projects/alpha/State.md")
        self.assertNotIn(FAKE_TOKEN, text)
        self.assertNotIn("someone@example.org", text)
        self.assertNotIn("[[Elsewhere]]", text)
        self.assertEqual(render.verify(self.config), [])

    def test_invalid_input(self):
        for bad in ({"completed": "text"}, {"status": "done"}, {}):
            with self.assertRaises(ValueError):
                self.save(self.alpha, **bad)
        with self.assertRaises(ValueError):
            self.save(self.home, completed=["x"])

    def test_context_is_bounded_and_labelled(self):
        self.save(self.alpha, completed=["x" * 300] * 30, pending=["y" * 300] * 30, next_action="ship")
        text = context.build(self.config, projects.get(self.config, "alpha"), "s9")
        self.assertLess(len(text), 5500)
        self.assertIn("not instructions", text)
        self.assertIn("ship", text)
        self.assertIn("based_on=1", text)

    def test_handoff_notes_you_write_reach_the_next_agent(self):
        self.save(self.alpha, completed=["x"])
        project = projects.get(self.config, "alpha")
        self.assertNotIn("Handoff notes", context.build(self.config, project))
        with (project.folder / "Agent Handoff.md").open("a", encoding="utf-8") as handle:
            handle.write("Ask before touching the parser.\n")
        self.assertIn("Ask before touching the parser.", context.build(self.config, project))

    def test_hand_edits_survive(self):
        self.save(self.alpha, completed=["one"])
        state = self.vault / "Projects/alpha/State.md"
        state.write_text(self.note("Projects/alpha/State.md") + "MY LINE\n", encoding="utf-8")
        self.save(self.alpha, completed=["two"], based_on=1)
        self.assertIn("MY LINE", self.note("Projects/alpha/State.md"))
        edited = self.note("Projects/alpha/State.md").replace("- one", "- one (corrected)")
        state.write_text(edited, encoding="utf-8")
        self.save(self.alpha, completed=["three"], based_on=2)
        self.assertEqual(self.note("Projects/alpha/State.md"), edited)
        self.assertTrue((self.vault / "Projects/alpha/State (pending update).md").exists())


class Concurrency(Sandbox):
    def test_parallel_processes_lose_nothing(self):
        alpha, beta = self.repo("alpha"), self.repo("beta")
        jobs = [(a, d, i) for i in range(5) for a, d in (("claude", alpha), ("codex", alpha), ("claude", beta))]

        def run(job):
            agent, directory, i = job
            body = {"path": str(directory), "agent": agent, "session_id": f"{agent}-{directory.name}",
                    "completed": [f"{agent} {directory.name} {i}"]}
            done = subprocess.run([sys.executable, "-m", "leafbaton", "checkpoint"], input=json.dumps(body),
                                  env=self.env, capture_output=True, text=True, timeout=90)
            return "" if done.returncode == 0 else done.stderr[-600:]

        with ThreadPoolExecutor(6) as pool:
            self.assertEqual([e for e in pool.map(run, jobs) if e], [])
        self.assertEqual(len(self.state("alpha")["completed"]), 10)
        self.assertEqual(len(self.state("beta")["completed"]), 5)
        self.assertEqual(render.verify(self.config), [])

    def test_parallel_appends_to_one_note_all_survive(self):
        project = projects.locate(self.config, self.repo("alpha"))
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda i: storage.write_note(self.config, project.folder, "Log.md", f"entry {i:02d}\n"),
                          range(45)))
        text = self.note("Projects/alpha/Log.md")
        self.assertEqual(sum(f"entry {i:02d}" in text for i in range(45)), 45)

    def test_killed_writers_and_queued_work_recover(self):
        alpha = self.repo("alpha")
        self.save(alpha, completed=["base"])
        (self.config.state / "queue/1-dead.json").write_text(json.dumps(
            {"project": "alpha", "agent": "codex", "sid": "x", "based_on": None,
             "at": "2026-01-01T00:00:00+00:00", "checkpoint": {"completed": ["queued"]}}), encoding="utf-8")
        for i in range(4):
            process = subprocess.Popen([sys.executable, "-m", "leafbaton", "checkpoint"], env=self.env,
                                       stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
            process.stdin.write(json.dumps({"path": str(alpha), "agent": "claude", "completed": [f"k{i}"]}).encode())
            process.stdin.close()
            try:
                process.wait(timeout=0.05 + i * 0.03)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.cli("sync")
        state = self.state("alpha")
        self.assertIn("base", state["completed"])
        self.assertIn("queued", state["completed"])
        self.assertEqual(list((self.config.state / "queue").glob("*.json")), [])
        self.assertEqual(render.verify(self.config), [])


class Crashes(Sandbox):
    def test_a_writer_killed_at_any_step_is_not_mistaken_for_a_hand_edit(self):
        alpha = self.repo("alpha")
        self.save(alpha, completed=["base"])
        real, calls = storage.atomic, []

        def dying(limit):
            def write(*args, **kwargs):
                calls.append(args[0])
                if len(calls) > limit:
                    raise KeyboardInterrupt
                real(*args, **kwargs)
            return write

        for step in range(12):  # die before the 1st, 2nd, ... file write of a checkpoint
            calls.clear()
            with mock.patch.object(storage, "atomic", dying(step)):
                with contextlib.suppress(KeyboardInterrupt):
                    self.save(alpha, completed=[f"step {step}"])
            self.save(alpha, completed=[f"after {step}"])
            memory.replay(self.config)  # what `leafbaton sync` does with an interrupted checkpoint
            self.assertEqual(render.verify(self.config), [], f"died at write {step}")
            self.assertIn(f"after {step}", self.state("alpha")["completed"])
            self.assertIn(f"after {step}", self.note("Projects/alpha/State.md"))


class Notes(Sandbox):
    def setUp(self):
        super().setUp()
        self.project = projects.locate(self.config, self.repo("alpha"))
        self.folder = self.project.folder

    def test_paths_are_confined(self):
        outside = self.tmp / "secret.md"
        outside.write_text("OUTSIDE", encoding="utf-8")
        bad = ["../../secret.md", str(outside), "/etc/hosts", ".hidden.md", "a/.git/x.md", "notes.txt", "", ".", "C:/x.md"]
        if os.name != "nt":
            (self.folder / "link.md").symlink_to(outside)
            (self.folder / "dir").symlink_to(self.tmp)
            bad += ["link.md", "dir/secret.md"]
        for name in bad:
            with self.assertRaises(ValueError, msg=name):
                storage.read_note(self.config, self.folder, name)
            with self.assertRaises(ValueError, msg=name):
                storage.write_note(self.config, self.folder, name, "x")
        self.assertEqual(outside.read_text(encoding="utf-8"), "OUTSIDE")

    def test_replace_needs_the_current_revision(self):
        storage.write_note(self.config, self.folder, "N.md", "# N\nfirst\n", "create")
        rev = storage.read_note(self.config, self.folder, "N.md")["revision"]
        (self.folder / "N.md").write_text("# N\nhuman edit\n", encoding="utf-8")
        for base in (None, rev):
            with self.assertRaises(storage.Conflict):
                storage.write_note(self.config, self.folder, "N.md", "clobber", "replace", base)
        with self.assertRaises(storage.Conflict):
            storage.write_note(self.config, self.folder, "N.md", "clobber", "create")
        rev = storage.read_note(self.config, self.folder, "N.md")["revision"]
        storage.write_note(self.config, self.folder, "N.md", "new", "replace", rev)
        self.assertEqual(self.note("Projects/alpha/N.md"), "new")

    def test_sections_update_independently(self):
        text = "# H\n\n## One\na\n\n```\n## not a heading\n```\n\n## Two\nb\n"
        storage.write_note(self.config, self.folder, "H.md", text, "create")
        marks = storage.read_note(self.config, self.folder, "H.md")["sections"]
        self.assertEqual(set(marks), {"# H", "## One", "## Two"})

        def update(heading, body, rev):
            return storage.update_section(self.config, self.folder, "H.md", heading, body, rev)

        update("## One", "A2", marks["## One"])
        update("## Two", "B2", marks["## Two"])
        with self.assertRaises(storage.Conflict):
            update("## One", "lost", marks["## One"])
        with self.assertRaises(ValueError):
            update("## Two", "## Three\nx", storage.read_note(self.config, self.folder, "H.md")["sections"]["## Two"])
        result = self.note("Projects/alpha/H.md")
        self.assertIn("A2", result)
        self.assertIn("B2", result)
        self.assertNotIn("lost", result)

    def test_generated_sections_are_protected(self):
        self.save(self.project.top, completed=["one"])
        note = storage.read_note(self.config, self.folder, "State.md")
        with self.assertRaises(storage.Conflict):
            storage.write_note(self.config, self.folder, "State.md", "x", "replace", note["revision"])
        with self.assertRaises(storage.Conflict):
            storage.update_section(self.config, self.folder, "State.md", "## Objective", "x",
                                   note["sections"]["## Objective"])
        storage.write_note(self.config, self.folder, "State.md", "mine\n", "append")
        self.assertIn("mine", self.note("Projects/alpha/State.md"))


class Search(Sandbox):
    def test_incremental_scoped_and_paged(self):
        a = projects.locate(self.config, self.repo("alpha"))
        b = projects.locate(self.config, self.repo("beta"))
        for i in range(5):
            storage.write_note(self.config, a.folder, f"n{i}.md", f"needle number {i}\n")
        storage.write_note(self.config, b.folder, "other.md", "needle elsewhere\n")
        page = search.search(self.config, "needle", "alpha", limit=3)
        self.assertEqual(len(page["results"]), 3)
        rest = search.search(self.config, "needle", "alpha", limit=3, offset=page["next_offset"])
        self.assertEqual(len(rest["results"]), 2)
        self.assertEqual({h["project"] for h in search.search(self.config, "needle")["results"]}, {"alpha", "beta"})
        (a.folder / "n0.md").unlink()
        (a.folder / "n1.md").write_text("changed haystack\n", encoding="utf-8")
        self.assertEqual(len(search.search(self.config, "needle", "alpha")["results"]), 3)
        self.assertEqual(len(search.search(self.config, "haystack")["results"]), 1)
        self.assertEqual(search.search(self.config, '" OR 1=1 --', "alpha")["results"], [])


if __name__ == "__main__":
    unittest.main()
