"""The only module that knows which operating system it is on.

Process inspection is implemented for Linux (including WSL2). Elsewhere it answers "unknown",
and session status is then derived from recorded lifecycle events alone.
"""
import contextlib
import os
import sys
from pathlib import Path

LINUX = sys.platform.startswith("linux")


@contextlib.contextmanager
def file_lock(path, shared=False):
    """Advisory lock held across processes. Shared locks are exclusive on Windows."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+b") as handle:
        if os.name == "nt":  # pragma: no cover - exercised on Windows CI only
            import msvcrt
            import time

            handle.seek(0)
            while True:
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.02)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
            yield


def process(pid):
    """{ppid, tty, start, name} for a live process, or None when unknown."""
    if not LINUX:
        return None
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return {"ppid": int(fields[1]), "tty": int(fields[4]), "start": fields[19],
                "name": Path(f"/proc/{pid}/comm").read_text().strip()}
    except (OSError, IndexError, ValueError):
        return None


def client_process(name, pid=None):
    """(pid, start) of the nearest client with this executable name above us, else None.

    Never look past it: a client started by another agent must not be tied to that outer agent's process.
    A Codex without a terminal is its long-lived background server, which says nothing about a session.
    """
    pid = pid or os.getppid()
    for _ in range(8):
        info = process(pid)
        if not info:
            return None
        if info["name"] == name:
            return None if name == "codex" and not info["tty"] else (pid, info["start"])
        pid = info["ppid"]
    return None


def alive(pid, start):
    info = process(pid)
    if not LINUX:
        return None
    return bool(info and info["start"] == start)


def terminals(name, directory):
    """How many interactive processes of this name work inside the directory, or None."""
    if not LINUX:
        return None
    count = 0
    for entry in Path("/proc").glob("[0-9]*"):
        info = process(entry.name)
        if info and info["name"] == name and info["tty"]:
            try:
                cwd = Path(os.readlink(entry / "cwd"))
            except OSError:
                continue
            count += cwd == Path(directory) or Path(directory) in cwd.parents
    return count
