"""Everything runs in a throwaway home, vault and project root."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))
FAKE_TOKEN = "ghp_" + "a1B2" * 9  # built at run time so scanners do not see a literal


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lb test é "))  # spaces and non-ASCII on purpose
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home, self.root, self.vault = self.tmp / "home", self.tmp / "projects", self.tmp / "vault"
        for folder in (self.home, self.root, self.vault):
            folder.mkdir()
        self.env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home),
                    "APPDATA": str(self.home / "AppData"), "LOCALAPPDATA": str(self.home / "Local"),
                    "LEAFBATON_CONFIG_DIR": str(self.tmp / "config"), "XDG_STATE_HOME": str(self.tmp / "xdg"),
                    "PYTHONPATH": str(SRC), "PYTHONIOENCODING": "utf-8"}
        for name in ("CODEX_HOME", "CLAUDE_CONFIG_DIR", "COPILOT_HOME"):
            self.env.pop(name, None)
        self.env.pop("XDG_CONFIG_HOME", None)
        previous = dict(os.environ)
        os.environ.clear()
        os.environ.update(self.env)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(previous)))
        from leafbaton import config

        self.config = config.write({"vault": str(self.vault), "roots": [str(self.root)],
                                    "state": str(self.tmp / "state"), "backups": str(self.tmp / "backups")})

    def repo(self, name, root=None):
        path = (root or self.root) / name
        path.mkdir(parents=True)
        git = ["git", "-C", str(path), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(path)], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True)
        return path

    def cli(self, *args, stdin="", check=True):
        result = subprocess.run([sys.executable, "-m", "leafbaton", *args], input=stdin, capture_output=True,
                                text=True, encoding="utf-8", env=self.env, timeout=60)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def hook(self, agent, event, cwd, sid="s1", **data):
        payload = {"hook_event_name": event, "session_id": sid, "cwd": str(cwd), **data}
        return self.cli("hook", agent, stdin=json.dumps(payload)).stdout

    def save(self, directory, agent="claude", sid="s1", **fields):
        from leafbaton import memory

        return memory.save_checkpoint(self.config, {"path": str(directory), "agent": agent, "session_id": sid, **fields})

    def state(self, name):
        from leafbaton import memory, projects

        return memory.state(self.config, projects.get(self.config, name).id)

    def note(self, relative):
        return (self.vault / relative).read_text(encoding="utf-8")
