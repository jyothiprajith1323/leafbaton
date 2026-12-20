"""Configuration and the state directory. Nothing here is specific to one machine."""
import json
import os
from pathlib import Path

from . import system


def config_dir():
    if os.environ.get("LEAFBATON_CONFIG_DIR"):
        return Path(os.environ["LEAFBATON_CONFIG_DIR"])
    if os.name == "nt":  # pragma: no cover
        return Path(os.environ.get("APPDATA", Path.home())) / "leafbaton"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "leafbaton"


def default_state_dir():
    if os.name == "nt":  # pragma: no cover
        return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "leafbaton" / "state"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "leafbaton"


class NotConfigured(RuntimeError):
    def __init__(self):
        super().__init__("Leafbaton is not configured yet: run `leafbaton init`")


class Config:
    def __init__(self, data, directory):
        self.data = data
        self.dir = Path(directory)
        self.vault = Path(data["vault"]).expanduser().resolve()
        self.roots = [Path(r).expanduser().resolve() for r in data.get("roots", [])]
        self.exclude = data.get("exclude", [])
        self.state = Path(data.get("state") or default_state_dir()).expanduser()
        self.read_only = bool(data.get("read_only"))
        self.stale_hours = float(data.get("stale_hours", 6))
        self.keep_backups = max(1, int(data.get("keep_backups", 7)))
        self.backups = Path(data.get("backups") or self.state.parent / "leafbaton-backups").expanduser()

    @property
    def disabled(self):
        return (self.dir / "disabled").exists()

    def prepare(self):
        for name in ("projects", "sessions", "spool", "queue", "locks", "runtime"):
            (self.state / name).mkdir(parents=True, exist_ok=True, mode=0o700)

    def lock(self, name, shared=False):
        return system.file_lock(self.state / "locks" / f"{name}.lock", shared)


def load(directory=None):
    directory = Path(directory or config_dir())
    path = directory / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NotConfigured() from None
    except ValueError as error:
        raise RuntimeError(f"{path} is not valid JSON ({error})") from None
    if not isinstance(data, dict) or not isinstance(data.get("vault"), str):
        raise RuntimeError(f"{path} must be an object with a \"vault\" path")
    config = Config(data, directory)
    config.prepare()
    return config


def write(data, directory=None):
    from .storage import atomic

    directory = Path(directory or config_dir())
    atomic(directory / "config.json", json.dumps(data, indent=2) + "\n")
    return load(directory)
