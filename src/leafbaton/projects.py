"""Which project a directory belongs to, the registry, and read-only git facts."""
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from .safety import clean, safe_name, slug, under
from .storage import atomic, load_json


class Project:
    def __init__(self, config, name, entry):
        self.name, self.entry = name, entry
        self.id = slug(name)
        self.folder = config.vault / "Projects" / name
        self.top = Path(entry["paths"][0])
        self.demo = bool(entry.get("demo"))

    @property
    def branch(self):
        return git_info(self.top, self.top)[2]


def registry(config):
    return load_json(config.state / "registry.json", {"projects": {}})


def save_registry(config, data):
    atomic(config.state / "registry.json", json.dumps(data, indent=2) + "\n")


def every(config):
    return [Project(config, n, e) for n, e in registry(config)["projects"].items()]


def get(config, name):
    projects = registry(config)["projects"]
    if name not in projects:
        raise ValueError(f"unknown project: {name}")
    return Project(config, name, projects[name])


def git_info(path, stop):
    """(worktree top, common git dir, branch, origin) without running git."""
    for directory in [path, *path.parents]:
        if not under(directory, stop):
            break
        dot = directory / ".git"
        if not dot.exists():
            continue
        gitdir = dot
        if dot.is_file():
            gitdir = (directory / dot.read_text(encoding="utf-8").split(":", 1)[1].strip()).resolve()
        common = gitdir
        if (gitdir / "commondir").is_file():
            common = (gitdir / (gitdir / "commondir").read_text(encoding="utf-8").strip()).resolve()
        branch = origin = ""
        if (gitdir / "HEAD").is_file():
            head = (gitdir / "HEAD").read_text(encoding="utf-8").strip()
            branch = head.split("refs/heads/", 1)[-1] if head.startswith("ref:") else head[:10]
        if (common / "config").is_file():
            found = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)',
                              (common / "config").read_text(encoding="utf-8", errors="replace"))
            if found:
                origin = re.sub(r"//[^/@]*@", "//", found[1])
        return directory, common, branch, origin.removesuffix(".git")
    return None, None, "", ""


def resolve(config, cwd):
    """(name or None, top, common, origin) for a directory inside a root, else None."""
    path = Path(cwd).expanduser().resolve()
    homes = [r for r in config.roots if under(path, r)]
    if not homes:
        return None
    root = max(homes, key=lambda r: len(r.parts))
    if path == root or any(p.startswith(".") for p in path.relative_to(root).parts):
        return None
    if any(under(path, root / x) for x in config.exclude):
        return None
    top, common, _, origin = git_info(path, root)
    known = registry(config)["projects"]
    here = str(top or path)
    for name, entry in known.items():
        if here in entry["paths"] or (common and str(common) in entry.get("git_dirs", [])):
            return name, top or path, common, origin
    for name, entry in known.items():
        if origin and origin in entry.get("remotes", []):
            return name, top or path, common, origin
    if not top:
        owners = [(len(p), n) for n, e in known.items() for p in e["paths"] if under(path, Path(p))]
        if owners:
            return max(owners)[1], path, common, origin
        # A plain folder that only holds repositories is a container, not a project.
        if not path.is_dir() or any((c / ".git").exists() for c in path.iterdir() if c.is_dir()):
            return None
    return None, top or path, common, origin


def locate(config, cwd, create=True, name=None):
    """The project for a directory, registering it when new and allowed."""
    with config.lock("registry"):
        hit = resolve(config, cwd)
        if not hit:
            return None
        found, top, common, origin = hit
        data = registry(config)
        if found:
            return Project(config, found, data["projects"][found])
        if not create or config.read_only:
            return None
        base = safe_name(name or top.name)
        candidate, number = base, 2
        while candidate in data["projects"] or slug(candidate) in {slug(n) for n in data["projects"]}:
            candidate, number = f"{base} ({number})", number + 1
        entry = {"paths": [str(top)], "git_dirs": [str(common)] if common else [],
                 "remotes": [origin] if origin else [],
                 "registered": datetime.now().astimezone().isoformat(timespec="seconds")}
        data["projects"][candidate] = entry
        save_registry(config, data)
    project = Project(config, candidate, entry)
    for file, text in (
            ("Overview.md", f"# {candidate}\n\n- Remote: {clean(origin) or 'none'}\n"
                            f"- Registered: {entry['registered'][:10]}\n\n[[State]] · [[Agent Handoff]]\n"),
            ("Agent Handoff.md", f"# {candidate}: handoff notes\n\nFree-form notes for the next agent. "
                                 f"The current checkpoint is in [[State]].\n")):
        if not (project.folder / file).exists():
            atomic(project.folder / file, text, 0o644)
    from .render import render_project

    render_project(config, project)
    return project


def git(top, *args, timeout=5):
    try:
        result = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-C", str(top), *args],
                                capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def git_facts(top):
    if not (Path(top) / ".git").exists():
        return {}
    changed = git(top, "status", "--porcelain", "--untracked-files=no")
    return {"commit": git(top, "rev-parse", "--short", "HEAD") or "no commits",
            "dirty": None if changed is None else len(changed.splitlines()),
            "branch": git(top, "branch", "--show-current") or "detached"}
