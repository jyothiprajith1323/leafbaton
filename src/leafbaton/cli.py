"""The `leafbaton` command."""
import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from . import config as configuration


def parser():
    top = argparse.ArgumentParser(prog="leafbaton", description="Shared project memory for AI coding agents.")
    top.add_argument("--version", action="version", version=__version__)
    sub = top.add_subparsers(dest="command", metavar="command")

    def add(name, help_text):
        return sub.add_parser(name, help=help_text, description=help_text)

    for name, help_text in (("init", "create the configuration and vault"),
                            ("setup", "connect coding agents (interactive unless --yes)")):
        p = add(name, help_text)
        p.add_argument("--vault", help="Markdown vault folder (default: ~/leafbaton-vault)")
        p.add_argument("--root", action="append", default=[], help="folder that holds your projects (repeatable)")
        p.add_argument("--yes", action="store_true", help="never prompt")
        if name == "setup":
            p.add_argument("--agent", action="append", default=[], help="claude, codex, antigravity, ...")
            p.add_argument("--all", action="store_true", help="every agent detected on this machine")
            p.add_argument("--dry-run", action="store_true", help="show the changes and write nothing")
    p = add("uninstall", "remove what setup added (your vault is kept)")
    p.add_argument("--agent", action="append", default=[])
    p.add_argument("--all", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    for name, help_text in (("doctor", "check configuration and observed execution"), ("status", "connected sessions"),
                            ("projects", "registered projects"), ("sessions", "all recorded sessions"),
                            ("sync", "apply queued work and redraw notes"), ("verify", "check vault consistency"),
                            ("backup", "back up vault, state and configuration"), ("disable", "stop hooks and writes"),
                            ("enable", "resume"), ("demo", "build a synthetic example project in the first root")):
        add(name, help_text)
    p = add("restore", "unpack a backup into an empty folder and check it")
    p.add_argument("archive")
    p.add_argument("destination")
    p = add("mcp", "run the MCP server over stdio")
    p.add_argument("--read-only", action="store_true", help="expose only tools that read")
    p.add_argument("--project", help="restrict the server to one project")
    p = add("hook", "handle an agent lifecycle event (used by agents)")
    p.add_argument("agent")
    p.add_argument("event", nargs="?")
    p = add("context", "print the context an agent would receive")
    p.add_argument("path", nargs="?", default=".")
    p = add("register", "register a project directory")
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--name")
    add("checkpoint", "save a checkpoint read as JSON from standard input")
    p = add("search", "search project notes")
    p.add_argument("query", nargs="+")
    p.add_argument("--project")
    return top


def obsidian_vaults():
    """Vaults the Obsidian desktop app knows about, if it is installed."""
    from .installer import app_data

    try:
        data = json.loads((app_data("obsidian") / "obsidian.json").read_text(encoding="utf-8"))
        return [v["path"] for v in data.get("vaults", {}).values() if Path(v.get("path", "")).is_dir()]
    except (OSError, ValueError, AttributeError, KeyError):
        return []


def ask(question, default=""):
    answer = input(f"{question}" + (f" [{default}]" if default else "") + ": ").strip()
    return answer or default


def initialise(args, interactive):
    try:
        existing = configuration.load()
    except configuration.NotConfigured:
        existing = None
    if existing and not (args.vault or args.root):
        return existing
    data = dict(existing.data) if existing else {}
    vault = args.vault or data.get("vault")
    if not vault:
        default = str(Path.home() / "leafbaton-vault")
        if interactive:
            found = obsidian_vaults()
            if found:
                print("Obsidian vaults on this machine:\n" + "\n".join(f"  {v}" for v in found))
                print("A separate vault keeps agent-written notes apart from your own.")
            vault = ask("Vault folder", default)
        else:
            vault = default
    roots = args.root or data.get("roots")
    if not roots:
        if not interactive:
            raise SystemExit("error: give at least one --root (the folder that holds your projects)")
        roots = [r.strip() for r in ask("Folders that hold your projects (comma separated)",
                                        str(Path.home() / "projects")).split(",") if r.strip()]
    roots = [str(Path(r).expanduser().resolve()) for r in roots]
    vault = str(Path(vault).expanduser().resolve())
    if Path(vault) == Path.home() or any(r == str(Path(r).anchor) for r in roots):
        raise SystemExit("error: the vault cannot be your home folder, and a root cannot be a whole disk")
    data.update(vault=vault, roots=roots)
    Path(vault, "Projects").mkdir(parents=True, exist_ok=True)
    settings = configuration.write(data)
    print(f"Configuration: {settings.dir / 'config.json'}\nVault: {settings.vault}\nRoots: {', '.join(roots)}")
    return settings


def setup(args):
    from . import installer

    interactive = not args.yes and sys.stdin.isatty()
    if "archive-v0" in Path(installer.__file__).parts and not args.dry_run:
        raise SystemExit("error: this copy runs from uv's temporary cache (uvx), which agents cannot rely on.\n"
                         "Install it first: uv tool install git+https://github.com/jyothiprajith1323/leafbaton")
    if args.dry_run:
        chosen = args.agent or installer.detected()
        try:
            current = configuration.load()
        except configuration.NotConfigured:
            current = None
        for name in chosen:
            print(f"\n# {installer.AGENTS.get(name, (name,))[0]}")
            for edit in installer.plan(name, current):
                print(edit.diff() or f"(no change: {edit.path})")
        print("\nDry run: nothing was written.")
        return 0
    settings = initialise(args, interactive)
    found = installer.detected()
    chosen = args.agent or (found if args.all else [])
    if not chosen:
        if not interactive:
            raise SystemExit("error: give --agent NAME or --all")
        if not found:
            print("No supported coding agent detected. Use `--agent NAME` to install anyway.")
            return 1
        for name in found:
            label, _, _, automatic = installer.AGENTS[name]
            kind = "automatic context and progress" if automatic else "MCP tools and instructions only"
            if ask(f"Connect {label} ({kind})? y/n", "y").lower().startswith("y"):
                chosen.append(name)
    done = []
    for name in chosen:
        try:
            edits = installer.plan(name, settings)
            changed = [e for e in edits if e.changed]
            print(f"\n# {installer.AGENTS[name][0]}")
            for edit in changed:
                print(edit.diff())
            if changed and interactive and not ask("Apply these changes? y/n", "y").lower().startswith("y"):
                continue
            paths, saved = installer.apply(settings, name, edits)
            print(f"updated {len(paths)} file(s)" + (f"; originals in {saved}" if saved.exists() else ""))
            done.append(name)
        except installer.Refused as error:
            print(f"skipped {name}: {error}")
    tools = installer.check_server()
    print(f"\nMCP server check: {'ok, ' + str(tools) + ' tools' if tools else 'FAILED'}")
    for name in done:
        label, _, _, automatic = installer.AGENTS[name]
        note = "restart it" + ("; then approve the hooks with /hooks" if name == "codex" else "")
        print(f"  {label}: connected ({'MCP and lifecycle hooks' if automatic else 'MCP and instructions'}); {note}")
    return 0 if tools and done else 1


def uninstall(args, settings):
    from . import installer

    recorded = list(json.loads(installer.manifest_path(settings).read_text())) \
        if installer.manifest_path(settings).exists() else []
    chosen = args.agent or (recorded if args.all else [])
    if not chosen:
        raise SystemExit(f"error: give --agent NAME or --all (installed: {', '.join(recorded) or 'none'})")
    for name in chosen:
        edits, kept = installer.uninstall(settings, name, args.dry_run)
        for edit in edits:
            if args.dry_run:
                print(edit.diff())
        print(f"{'would remove' if args.dry_run else 'removed'}: {name}")
        for line in kept:
            print("  " + line)
    print("Your vault, state and backups are untouched.")
    return 0


def report(settings, command):
    from . import memory, projects, sessions

    if command == "status":
        real = [p for p in projects.every(settings)]
        queued = len(list((settings.state / "queue").glob("*.json")))
        print(f"leafbaton {__version__} · {'DISABLED' if settings.disabled else 'enabled'} · "
              f"{len(real)} project(s) · queued {queued}")
    if command == "projects":
        for project in projects.every(settings):
            current = memory.state(settings, project.id)
            print(f"{project.name:32} rev {current['rev']:<4} {current.get('updated', '')[:16] or '-':16} {project.top}")
        return 0
    records, seen = sessions.records(settings), {}
    if command == "status":
        records = [r for r in records if sessions.connected(settings, r, seen)]
    else:
        print(f"{'AGENT':9} {'SESSION':13} {'STATUS':18} {'LAST ACTIVITY':16} PROJECT")
    for record in records[:40]:
        label, why = sessions.status(settings, record, seen)
        print(f"{record['agent']:9} {sessions.short(record['sid']):13} {label:18} {record['last_at'][:16]} "
              f"{record['project']}" + (f"  ({why})" if command == "status" else ""))
    return 0


def doctor(settings):
    from . import installer, sessions

    installed = json.loads(installer.manifest_path(settings).read_text()) \
        if installer.manifest_path(settings).exists() else {}
    print(f"leafbaton {__version__}\nConfiguration")
    ok = True
    for label, good in (("vault folder exists", settings.vault.is_dir()),
                        ("every root exists", all(r.is_dir() for r in settings.roots)),
                        ("state folder writable", os.access(settings.state, os.W_OK)),
                        ("MCP server starts", installer.check_server() > 0)):
        ok &= good
        print(f"  {'ok' if good else 'NO'}  {label}")
    for name, (label, found, _, automatic) in installer.AGENTS.items():
        if name not in installed and not found():
            continue
        agent = sessions.canonical(name)
        runtime = settings.state / "runtime" / f"{agent}.json"
        seen = json.loads(runtime.read_text()) if runtime.exists() else {}
        gone = [f"{path}: {e['kind']} {e.get('event', '')}".rstrip()
                for path, item in installed.get(name, {}).items()
                for e in installer.missing(path, item["entries"])]
        last = lambda key: f"{seen[key]['at'][:19]} ({seen[key]['what']})" if key in seen else "none observed"
        state = "no" if name not in installed else "INCOMPLETE: run setup again" if gone else "yes"
        dead = [p for item in installed.get(name, {}).values() for p in installer.dead_paths(item["entries"])]
        if dead and not gone:
            state = "BROKEN: run setup again"
        ok &= not gone and not dead
        print(f"{label}\n  configured by setup    {state}")
        for line in gone:
            print(f"    missing: {line}")
        for line in sorted(set(dead)):
            print(f"    no such file: {line}")
        print(f"  integration            {'lifecycle hooks and MCP' if automatic else 'MCP and instructions'}")
        print(f"  last MCP call          {last('mcp_ok')}")
        if automatic:
            print(f"  last hook run          {last('hook_ok')}")
            if name == "codex":
                print("  hook approval          cannot be inspected from here: check /hooks in Codex")
        print(f"  last error             {last('hook_error') if 'hook_error' in seen else 'none recorded'}")
    return 0 if ok else 1


def main(argv=None):
    args = parser().parse_args(argv)
    command = args.command
    if not command:
        parser().print_help()
        return 0
    if command == "hook":
        from . import hooks

        return hooks.run(args.agent, args.event)
    try:
        if command == "init":
            initialise(args, not args.yes and sys.stdin.isatty())
            return 0
        if command == "setup":
            return setup(args)
        if command == "restore":
            from . import backup

            print(f"restored and checked {backup.restore(args.archive, args.destination)} files into {args.destination}")
            return 0
        if command in ("disable", "enable"):
            flag = configuration.config_dir() / "disabled"
            flag.parent.mkdir(parents=True, exist_ok=True)
            flag.touch() if command == "disable" else flag.unlink(missing_ok=True)
            print(f"Leafbaton hooks and writes {command}d")
            return 0
        if command == "mcp":
            from . import mcp

            try:
                settings = configuration.load()
            except configuration.NotConfigured:
                settings = None  # still answer, so the client can show why the tools do not work yet
            return mcp.serve(settings, args.read_only, args.project)
        settings = configuration.load()
        if command in ("status", "projects", "sessions"):
            return report(settings, command)
        if command == "doctor":
            return doctor(settings)
        if command == "uninstall":
            return uninstall(args, settings)
        from . import backup, context, demo, memory, projects, render, search, sessions

        if command == "sync":
            applied = memory.replay(settings)
            for project in projects.every(settings):
                with settings.lock("p-" + project.id):
                    for record in sessions.records(settings, project.id):
                        before = json.dumps(record)
                        work = sessions.drain(settings, record)
                        if json.dumps(record) != before:
                            sessions.save(settings, record)
                            render.render_session(settings, project, record)
                        sessions.commit(work)
                    render.render_project(settings, project)
            render.render_dashboard(settings)
            print(f"synced {len(projects.every(settings))} project(s); applied {applied} queued checkpoint(s)")
        elif command == "verify":
            problems = render.verify(settings)
            print("\n".join(problems) or "vault and state are consistent")
            return 1 if problems else 0
        elif command == "backup":
            print(backup.create(settings))
        elif command == "demo":
            project = demo.build(settings)
            print(f"built the synthetic project {project.name} in {project.top}; open {settings.vault}/Dashboard.md")
        elif command in ("context", "register"):
            project = projects.locate(settings, args.path, create=True, name=getattr(args, "name", None))
            if not project:
                raise SystemExit("error: not a project inside a configured root")
            print(context.build(settings, project) if command == "context" else f"{project.name}: {project.folder}")
        elif command == "checkpoint":
            raw = json.load(sys.stdin)
            print(json.dumps(memory.save_checkpoint(settings, raw)))
        elif command == "search":
            print(json.dumps(search.search(settings, " ".join(args.query), args.project), indent=2, ensure_ascii=False))
        return 0
    except (ValueError, RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
