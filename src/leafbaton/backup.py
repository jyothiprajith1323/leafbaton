"""Local, bounded, verifiable backups of the vault, state and configuration."""
import hashlib
import io
import json
import os
import tarfile
from datetime import datetime
from pathlib import Path, PurePosixPath

from .storage import atomic

# setup-backups hold whole agent config files, which may contain other servers' secrets.
SKIP_DIRS = {".git", ".trash", "locks", "__pycache__", "setup-backups"}
SKIP_FILES = {"search.db", "search.db-journal"}


def _files(prefix, root):
    for directory, folders, names in os.walk(root, followlinks=False):
        folders[:] = [f for f in folders if f not in SKIP_DIRS]
        for name in names:
            path = Path(directory) / name
            if path.is_symlink() or name.endswith(".tmp") or name in SKIP_FILES:
                continue
            yield f"{prefix}/{path.relative_to(root).as_posix()}", path


def create(config):
    config.backups.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = config.backups / f"leafbaton-{datetime.now():%Y%m%d-%H%M%S}.tgz"
    partial = target.with_suffix(".partial")
    sources = dict([*_files("vault", config.vault), *_files("state", config.state), *_files("config", config.dir)])
    manifest = {}
    os.close(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600))
    with tarfile.open(partial, "w:gz") as tar:
        for name in sorted(sources):
            data = sources[name].read_bytes()
            manifest[name] = hashlib.sha256(data).hexdigest()
            info = tarfile.TarInfo(name)
            info.size, info.mode, info.mtime = len(data), 0o600, int(sources[name].stat().st_mtime)
            tar.addfile(info, io.BytesIO(data))
        data = json.dumps(manifest, indent=1).encode()
        info = tarfile.TarInfo("MANIFEST.json")
        info.size, info.mode = len(data), 0o600
        tar.addfile(info, io.BytesIO(data))
    os.replace(partial, target)
    for old in sorted(config.backups.glob("leafbaton-*.tgz"))[:-config.keep_backups]:
        old.unlink()
    return target


def restore(archive, destination):
    """Unpack into an empty folder and check every hash. Never writes over a live installation."""
    destination = Path(destination)
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("the restore folder must be empty")
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        for member in members:
            path = PurePosixPath(member.name)
            if not member.isreg() or path.is_absolute() or ".." in path.parts or "\\" in member.name or ":" in member.name:
                raise ValueError("the archive holds an unsafe entry; nothing was restored")
        contents = {m.name: tar.extractfile(m).read() for m in members}
    try:
        manifest = json.loads(contents["MANIFEST.json"])
    except (KeyError, ValueError):
        raise ValueError("not a Leafbaton backup: no manifest") from None
    bad = [n for n, h in manifest.items() if hashlib.sha256(contents.get(n, b"")).hexdigest() != h]
    if bad or set(contents) - set(manifest) - {"MANIFEST.json"}:
        raise ValueError("the archive does not match its manifest; nothing was restored")
    for name in manifest:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic(target, contents[name].decode("utf-8", "surrogateescape"), 0o600) if _is_text(contents[name]) \
            else target.write_bytes(contents[name])
    return len(manifest)


def _is_text(data):
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False
