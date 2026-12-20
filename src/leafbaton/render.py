"""Markdown views: session notes, project state, dashboard. Plus the search index and vault checks."""
import json
import re
from datetime import datetime

from . import projects, sessions
from .memory import LISTS, now, state
from .safety import SECRETS, inert
from .storage import END, load_json, read_text, write_generated


def bullets(items, empty="- none recorded"):
    return "\n".join(f"- {i}" for i in items) or empty


def render_session(config, project, record):
    checkpoint = inert(record.get("checkpoint", {}))
    complete = bool(record.get("checkpoint_at")) and record["checkpoint_at"] >= record.get("last_work_at", "")
    out = [f"---\ntype: session\nproject: {json.dumps(project.name, ensure_ascii=False)}\nagent: {record['agent']}\n"
           f"checkpoint: {'complete' if complete else 'incomplete'}\n---\n",
           f"# {project.name}: {record['agent']} session {sessions.short(record['sid'])}\n",
           f"- Started: {record['started']}\n- Last activity: {record['last_at']}\n"
           f"- Branch: `{record.get('branch') or '-'}` · Commit: `{record.get('commit') or '-'}`\n"
           f"- Prompts received: {record['prompts']} (text is not stored)\n"]
    if not complete:
        out.append("> **Checkpoint incomplete:** no agent summary covers the latest recorded work.\n")
    out += [f"## Objective\n{checkpoint.get('objective', 'not recorded')}\n",
            f"## Next action\n{checkpoint.get('next_action', 'not recorded')}\n"]
    for key, title in LISTS.items():
        items = list(checkpoint.get(key, []))
        if key == "files":
            items += [f"`{f}`" for f in record["files"] if f not in items]
        if key == "verification":
            items += [f"observed: `{t['cmd']}` {t['result']} ({t['at'][11:16]})" for t in record["tests"]]
        out.append(f"## {title}\n{bullets(items)}\n")
    write_generated(config, project.folder / "Sessions" / f"{record['note']}.md", "\n".join(out))


def render_project(config, project):
    current = state(config, project.id)
    seen = {}
    every = [(r, *sessions.status(config, r, seen)) for r in sessions.records(config, project.id)]
    shown = [x for x in every if x[1] != "Record"][:8]
    label = min((lab for _, lab, _ in shown), key=sessions.ORDER.index, default="Unknown")
    if current.get("status") == "blocked" and label not in ("Running", "Actively executing"):
        label = "Blocked"
    head = ("---\ntype: state\n"
            + "".join(f"{k}: {json.dumps(v or '', ensure_ascii=False)}\n" for k, v in (
                ("project", project.name), ("status", label), ("phase", current.get("phase")),
                ("objective", current.get("objective")), ("next_action", current.get("next_action")),
                ("agent", current.get("by"))))
            + f"updated: {current.get('updated', '')[:19]}\nrevision: {current['rev']}\n---\n")
    body = [head, f"# {project.name}: current state\n",
            (f"Revision {current['rev']} by {current['by']} at {current['updated'][:16]}" if current["rev"]
             else "No agent checkpoint yet.") + "\n",
            f"## Objective\n{current.get('objective', 'not recorded')}\n",
            f"## Current phase\n{current.get('phase', 'not recorded')}\n",
            f"## Next action\n{current.get('next_action', 'not recorded')}\n"]
    body += [f"## {title}\n{bullets(current.get(key, [])[-12:])}\n" for key, title in LISTS.items()]
    if current.get("conflicts"):
        body.append(f"## Conflicts to reconcile\n{bullets(current['conflicts'])}\n")
    body.append("## Sessions\n" + bullets([
        f"{r['agent']} `{sessions.short(r['sid'])}`: {lab} ({why}), last {r['last_at'][:16]}"
        + (f" [[Projects/{project.name}/Sessions/{r['note']}|record]]"
           if (project.folder / "Sessions" / f"{r['note']}.md").exists() else "")
        for r, lab, why in shown]))
    write_generated(config, project.folder / "State.md", "\n".join(body))


def _age(iso):
    return (now() - datetime.fromisoformat(iso)).total_seconds() / 3600


def render_dashboard(config):
    with config.lock("dashboard"):
        everything = projects.every(config)
        real = [p for p in everything if not p.demo]
        states = {p.name: state(config, p.id) for p in everything}

        def link(name):
            return f"[[Projects/{name}/State|{name}]]" if (config.vault / "Projects" / name / "State.md").exists() else name

        records = sessions.records(config)
        seen = {}
        open_now = [(r, *sessions.status(config, r, seen)) for r in records
                    if sessions.connected(config, r, seen) and r["project"] in states]
        recent = sorted((p.name for p in real if states[p.name]["rev"]), key=lambda n: states[n]["updated"], reverse=True)
        blocks = []
        for name in sorted({r["project"] for r, _, _ in open_now}):
            current = states[name]
            blocks.append(f"### {link(name)}")
            for record, label, why in open_now:
                if record["project"] != name:
                    continue
                mark = f"**▶ {label}**" if label in ("Running", "Actively executing") else f"○ {label}"
                blocks.append(f"- {mark} · {record['agent']} `{sessions.short(record['sid'])}` · {why} · "
                              f"last activity {record['last_at'][11:16]} · last checkpoint "
                              f"{record['checkpoint_at'][11:16] if record.get('checkpoint_at') else 'none'}")
            blocks += [f"\nObjective: {current.get('objective', 'not recorded')}  ",
                       f"Phase: {current.get('phase', 'not recorded')}  ",
                       f"Next action: {current.get('next_action', 'not recorded')}  ",
                       f"Blockers: {'; '.join(current.get('problems', [])[-3:]) or 'none recorded'}  ",
                       f"Verification: {'; '.join(current.get('verification', [])[-3:]) or 'none recorded'}\n"]

        def per(key, count=3):
            return [f"{link(n)}: {x}" for n in recent for x in states[n].get(key, [])[-count:]]

        sections = [
            ("Next actions", [f"{link(n)}: {states[n]['next_action']}" for n in recent if states[n].get("next_action")]),
            ("Waiting for approval", per("approvals")),
            ("Blockers", per("problems")),
            ("Latest progress", per("completed")),
            ("Failed tests observed", [f"{link(r['project'])}: `{t['cmd']}` ({r['agent']}, {t['at'][:16]})"
                                       for r in records if r["project"] in recent or r["project"] in states
                                       for t in {t['cmd']: t for t in r.get('tests', [])}.values()
                                       if t["result"] == "failed"]),
            ("Documentation freshness", [f"{link(p.name)}: " + (
                f"checkpoint {_age(states[p.name]['updated']):.0f} h old by {states[p.name]['by']}"
                if states[p.name]["rev"] else "no checkpoint yet") for p in real]),
        ]
        body = ["---\ncssclasses:\n  - leafbaton\n---\n", "# ENGINEERING DASHBOARD\n",
                f"generated {now().strftime('%Y-%m-%d %H:%M %Z')}\n",
                "## Connected agent sessions\n" + ("\n".join(blocks) or "- nothing connected") + "\n"]
        body += [f"## {title}\n{bullets(items[:14], '- nothing recorded')}\n" for title, items in sections]
        write_generated(config, config.vault / "Dashboard.md", "\n".join(body), "\n## Manual notes\n\n",
                        volatile=r"generated [^\n]+|\d+ h old")


def verify(config):
    """Broken links, hand-edited generated sections, possible secrets, unreadable or queued state."""
    problems = []
    hashes = load_json(config.state / "blocks.json", {})
    for path in config.vault.rglob("*.md"):
        relative = path.relative_to(config.vault)
        if any(part.startswith(".") for part in relative.parts):
            continue
        text = read_text(path)
        if any(rx.search(text) for rx in SECRETS):
            problems.append(f"possible secret or address: {relative}")
        if "Projects" == relative.parts[0] or relative.name == "Dashboard.md":
            for target in re.findall(r"\[\[([^\]|\\#]+)", re.sub(r"`[^`\n]*`", "", text)):
                options = [config.vault / target, config.vault / f"{target}.md", path.parent / f"{target}.md"]
                if not any(o.exists() for o in options):
                    problems.append(f"broken link in {relative}: {target}")
        if str(path) in hashes and END in text:
            head, marker, _ = text.partition(END)
            import hashlib

            if hashlib.sha256((head + marker).encode()).hexdigest() not in hashes[str(path)]:
                problems.append(f"hand-edited generated section (kept, not overwritten): {relative}")
    for path in [*(config.state / "sessions").glob("*.json"), *(config.state / "projects").glob("*.json")]:
        try:
            load_json(path)
        except (OSError, ValueError):
            problems.append(f"unreadable state file: {path.name}")
    queued = list((config.state / "queue").glob("*.json"))
    if queued:
        problems.append(f"{len(queued)} checkpoint(s) still queued: run `leafbaton sync`")
    return problems
