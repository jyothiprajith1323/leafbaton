"""Project state: structured checkpoints, conflicts, history."""
import hashlib
import json
import time
import uuid
from datetime import datetime

from . import projects, sessions
from .safety import clean, inert
from .storage import atomic, load_json

LISTS = {"completed": "Work completed", "files": "Files affected", "decisions": "Decisions",
         "verification": "Verification", "problems": "Blockers and known problems", "pending": "Pending tasks",
         "acceptance": "Acceptance criteria", "approvals": "Waiting for approval"}
ACCUMULATE = {"completed", "decisions", "files"}
SCALARS = ("objective", "phase", "next_action", "status")
STATUSES = ("active", "waiting", "blocked", "completed")


def now():
    return datetime.now().astimezone()


def state(config, project_id):
    return inert(load_json(config.state / "projects" / f"{project_id}.json", {"rev": 0, "history": []}))


def normalise(raw):
    checkpoint = {}
    for key in SCALARS:
        if raw.get(key):
            checkpoint[key] = clean(raw[key])
    if checkpoint.get("status") not in (None, *STATUSES):
        raise ValueError("status must be one of " + ", ".join(STATUSES))
    for key in (*LISTS, "resolved"):
        value = raw.get(key)
        if value is None:
            continue
        if not isinstance(value, list):
            raise ValueError(f"{key} must be a list of strings")
        checkpoint[key] = [clean(x, 300) for x in value[:30] if str(x).strip()]
    return checkpoint


def merge(current, checkpoint, fresh, who):
    """A writer that has not read the latest revision can add, never replace."""
    conflicts = []
    for key in SCALARS:
        if key in checkpoint:
            if fresh or not current.get(key) or current[key] == checkpoint[key]:
                current[key] = checkpoint[key]
            else:
                conflicts.append(f"{who} proposed {key.replace('_', ' ')}: {checkpoint[key]}")
    for key in LISTS:
        if key in checkpoint:
            old = current.get(key, [])
            if key in ACCUMULATE or not fresh:
                current[key] = (old + [x for x in checkpoint[key] if x not in old])[-40:]
            else:
                current[key] = checkpoint[key]
    for item in checkpoint.get("resolved", []):
        for key in ("pending", "problems", "approvals"):
            current[key] = [x for x in current.get(key, []) if x != item]
    if not fresh and current["rev"]:
        conflicts.append(f"{who} wrote without having read revision {current['rev']}; "
                         "lists were combined, not replaced")
    stamp = now().strftime("%Y-%m-%d %H:%M")
    current["conflicts"] = (([] if fresh else current.get("conflicts", []))
                            + [f"{stamp}: {c}" for c in conflicts])[-8:]
    return conflicts


def save_checkpoint(config, raw, create=True):
    """Queue durably, then apply. Repeating the same call changes nothing."""
    if config.read_only:
        raise ValueError("this server is read-only")
    project = projects.locate(config, raw["path"], create) if raw.get("path") else projects.get(config, raw.get("project"))
    if not project:
        raise ValueError("path is not inside a configured project root")
    checkpoint = normalise(raw)
    if not checkpoint:
        raise ValueError("the checkpoint has no content")
    agent = sessions.canonical(raw.get("agent") or "manual")
    sid = sessions.resolve(config, agent, clean(raw.get("session_id") or "", 64), project) or "manual"
    item = {"project": project.name, "agent": agent, "sid": sid, "based_on": raw.get("based_on"),
            "at": now().isoformat(timespec="seconds"), "checkpoint": checkpoint}
    queued = config.state / "queue" / f"{int(time.time() * 1000)}-{uuid.uuid4().hex[:8]}.json"
    atomic(queued, json.dumps(item))
    return apply(config, queued)


def apply(config, queued):
    from . import render

    with config.lock("queue-" + queued.stem):
        if not queued.exists():
            return {"applied": False, "reason": "already applied"}
        item = load_json(queued)
        project = projects.get(config, item["project"])
        checkpoint, agent, sid = item["checkpoint"], item["agent"], item["sid"]
        digest = hashlib.sha256(json.dumps([sid, checkpoint], sort_keys=True).encode()).hexdigest()[:16]
        with config.lock("p-" + project.id):
            current = load_json(config.state / "projects" / f"{project.id}.json", {"rev": 0, "history": []})
            path = sessions.record_path(config, agent, sid, project.id)
            record = load_json(path, {}) or sessions.new_record(project, agent, sid)
            if digest in current.get("seen", []):
                result = {"applied": False, "reason": "duplicate", "revision": current["rev"], "conflicts": []}
            else:
                based = item.get("based_on")
                seen = max(int(based) if based is not None else -1, record.get("seen_rev", -1))
                conflicts = merge(current, checkpoint, seen >= current["rev"], f"{agent} {sessions.short(sid)}")
                current["rev"] += 1
                current.update(updated=item["at"], by=agent, by_session=sid)
                current["seen"] = (current.get("seen", []) + [digest])[-200:]
                current["history"] = (current.get("history", []) + [
                    {"revision": current["rev"], "at": item["at"], "agent": agent, "session": sessions.short(sid),
                     **{k: v for k, v in checkpoint.items() if k != "files"}}])[-100:]
                atomic(config.state / "projects" / f"{project.id}.json", json.dumps(current, indent=1))
                result = {"applied": True, "revision": current["rev"], "conflicts": conflicts}
                if not conflicts:
                    record["seen_rev"] = current["rev"]
                record.update(checkpoint_at=item["at"], declared=checkpoint.get("status"))
                record.setdefault("checkpoint", {}).update(checkpoint)
            record["last_at"] = item["at"]
            atomic(path, json.dumps(record, indent=1), durable=False)
            render.render_session(config, project, record)
            render.render_project(config, project)
        queued.unlink(missing_ok=True)
    render.render_dashboard(config)
    return {"project": project.name, **result}


def replay(config):
    count = 0
    for queued in sorted((config.state / "queue").glob("*.json")):
        apply(config, queued)
        count += 1
    return count
