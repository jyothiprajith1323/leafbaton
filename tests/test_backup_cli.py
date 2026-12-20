import io
import json
import tarfile
import unittest

from helpers import Sandbox

from leafbaton import backup, config


class Backups(Sandbox):
    def test_backup_restore_and_retention(self):
        self.save(self.repo("alpha"), completed=["x"])
        self.config.backups.mkdir(parents=True)
        for i in range(9):
            (self.config.backups / f"leafbaton-20000101-00000{i}.tgz").write_bytes(b"old")
        archive = backup.create(self.config)
        self.assertEqual(len(list(self.config.backups.glob("*.tgz"))), 7)
        destination = self.tmp / "restored"
        self.assertGreater(backup.restore(archive, destination), 5)
        self.assertIn("x", (destination / "vault/Projects/alpha/State.md").read_text(encoding="utf-8"))
        with self.assertRaises(ValueError):
            backup.restore(archive, destination)

    def test_corrupted_and_hostile_archives_are_refused(self):
        bad = self.tmp / "bad.tgz"
        with tarfile.open(bad, "w:gz") as tar:
            info = tarfile.TarInfo("../escape")
            info.size = 1
            tar.addfile(info, io.BytesIO(b"x"))
        with self.assertRaises(ValueError):
            backup.restore(bad, self.tmp / "r1")
        self.assertFalse((self.tmp / "escape").exists())
        with tarfile.open(bad, "w:gz") as tar:
            for name, data in (("vault/a.md", b"tampered"), ("MANIFEST.json", b'{"vault/a.md": "00"}')):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        with self.assertRaises(ValueError):
            backup.restore(bad, self.tmp / "r2")


class Configuration(Sandbox):
    def test_corrupted_or_missing_configuration_is_explained(self):
        (self.config.dir / "config.json").write_text("{nope", encoding="utf-8")
        result = self.cli("status", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not valid JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        (self.config.dir / "config.json").unlink()
        with self.assertRaises(config.NotConfigured):
            config.load()
        self.assertIn("leafbaton init", self.cli("status", check=False).stderr)

    def test_missing_git_does_not_break_anything(self):
        alpha = self.repo("alpha")
        self.env["PATH"] = str(self.tmp / "empty")
        self.cli("checkpoint", stdin=json.dumps({"path": str(alpha), "agent": "x", "completed": ["y"]}))
        self.assertIn("y", self.cli("context", str(alpha)).stdout)

    def test_every_command_runs(self):
        self.cli("demo")
        for command in (["status"], ["projects"], ["sessions"], ["sync"], ["verify"], ["doctor"], ["backup"],
                        ["search", "sorting"], ["--version"], []):
            self.cli(*command)
        self.assertIn("RedOrbit", self.note("Dashboard.md"))

    def test_setup_without_a_root_fails_clearly(self):
        self.env["LEAFBATON_CONFIG_DIR"] = str(self.tmp / "fresh")
        result = self.cli("setup", "--yes", "--agent", "claude", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--root", result.stderr)


if __name__ == "__main__":
    unittest.main()
