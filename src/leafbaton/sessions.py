"""Session records, event spooling, liveness and status."""
import json
import os
import re
from pathlib import Path

from . import system
from .safety import clean
from .storage import atomic, load_json

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch", "write_to_file",
              "replace_file_content", "multi_replace_file_content", "write_file", "replace"}
SHELL_TOOLS = {"Bash", "shell", "exec_command", "run_command", "run_shell_command"}
TEST_RE = re.compile(r"\b(cargo (?:test|nextest|clippy)|pytest|python3? (?:-\w+ )*-m (?:unittest|pytest)|"
                     r"(?:npm|pnpm|yarn|bun) (?:run )?test|go test|make (?:test|check)|vitest|jest|"
                     r"(?:python3? )?\S*(?:tests?/\w+|check_\w+|test_\w+)\.py)\b")
ALIASES = {"claude-code": "claude", "claude-cli": "claude", "antigravity": "agy", "antigravity-cli": "agy",
           "codex-cli": "codex", "openai-codex": "codex", "gemini-cli": "gemini"}
MID_TURN = ("UserPromptSubmit", "PreInvocation", "PostToolUse", "PreCompact", "BeforeAgent")
ORDER = ["Actively executing", "Blocked", "Waiting for user", "Idle but connected",
         "Interrupted", "Completed", "Disconnected", "Stale", "Unknown", "Record"]


def canonical(agent):
    name = re.sub(r"[^a-z0-9]+", "-", str(agent).lower()).strip("-")
    return ALIASES.get(name, name or "manual")


def short(sid):
    """Long enough to tell time-ordered UUIDs apart."""
    return sid[:13]


def _file_id(sid):
    return re.sub(r"[^A-Za-z0-9_-]", "", sid)[:64] or "unknown"


def primary_path(config, agent, sid):
    return config.state / "sessions" / f"{canonical(agent)}-{_file_id(sid)}.json"


def record_path(config, agent, sid, project_id):
    """One record per session and project, so nothing carries from one project to another."""
    primary = primary_path(config, agent, sid)
    if load_json(primary, {}).get("project_id") in (None, project_id):
        return primary
    return primary.with_name(f"{primary.stem}--{project_id}.json")


def new_record(project, agent, sid):
    from .memory import now

    stamp = now().isoformat(timespec="seconds")
    return {"agent": agent, "sid": sid, "project": project.name, "project_id": project.id,
            "top": str(project.top), "started": stamp, "last_at": stamp, "branch": project.branch,
            "files": [], "tests": [], "prompts": 0, "seen": [],
            "note": f"{stamp[:10]} {agent} {short(_file_id(sid))}"}


def records(config, project_id=None):
    out = [load_json(p, {}) for p in (config.state / "sessions").glob("*.json")]
    out = [r for r in out if r and (project_id is None or r.get("project_id") == project_id)]
    return sorted(out, key=lambda r: r.get("last_at", ""), reverse=True)


def connected(config, record, seen=None):
    """True, False, or None when this platform or client gives no way to tell.

    Pass one dict as `seen` when checking many records: session files and the process table are then
    read once per group instead of once per record.
    """
    if record.get("ended") or record["agent"] == "manual" or not record.get("event"):
        return False
    if record.get("client_pid"):
        return system.alive(record["client_pid"], record.get("client_start"))
    seen = {} if seen is None else seen
    where = ("open", record["agent"], record.get("top", ""))
    if where not in seen:
        seen[where] = system.terminals(*where[1:])
    open_now = seen[where]
    if open_now is None:
        return None
    if not open_now:
        return False
    group = ("peers", record["agent"], record["project_id"])
    if group not in seen:
        seen[group] = [r["sid"] for r in records(config, record["project_id"]) if r["agent"] == record["agent"]
                       and r.get("event") and not r.get("ended") and not r.get("client_pid")]
    return record["sid"] in seen[group][:open_now]


def status(config, record, seen=None):
    """(label, evidence), from recorded events and live processes only. Idle is not stale."""
    from .memory import now
    from datetime import datetime

    if record["agent"] == "manual":
        return "Record", "written without an agent session"
    event = record.get("event")
    if record.get("ended"):
        if record.get("checkpoint_at", "") >= record.get("last_work_at", ""):
            return "Completed", "session ended"
        return "Disconnected", "ended with work no checkpoint covers"
    if not event:
        return "Unknown", "no lifecycle events (MCP calls only)"
    age = (now() - datetime.fromisoformat(record.get("last_event_at") or record["last_at"])).total_seconds() / 3600
    up = connected(config, record, seen)
    mid_turn = event in MID_TURN
    if up is False:
        if event == "interrupted":
            return "Interrupted", "client reported an interruption"
        if age > config.stale_hours:
            return "Stale", f"client gone, no event for {age:.0f} h"
        return ("Interrupted", "client gone in the middle of a turn") if mid_turn else (
            "Disconnected", "client gone without ending the session")
    note = "client open" if up else "from events only"
    if event == "interrupted":
        return "Interrupted", note
    if record.get("declared") == "blocked" and not mid_turn:
        return "Blocked", "declared in checkpoint"
    if up is None and age > config.stale_hours:
        return "Stale", f"no event for {age:.0f} h"
    if mid_turn:
        return ("Actively executing", note) if age <= config.stale_hours else ("Unknown", f"turn open {age:.0f} h")
    return ("Waiting for user", note) if event == "Stop" else ("Idle but connected", note)


def resolve(config, agent, given, project):
    """The session a tool call belongs to, or None. Never invents one, never guesses between two."""
    mine = [r for r in records(config) if r["agent"] == agent]
    if given and given != "manual":
        hits = [r for r in mine if r["sid"] == given] or (
            [r for r in mine if r["sid"].startswith(given)] if len(given) >= 8 else [])
        ids = {r["sid"] for r in hits}
        return ids.pop() if len(ids) == 1 else given
    here = [r for r in mine if r["project_id"] == project.id and r.get("event") and not r.get("ended")]
    client = system.client_process(agent)
    if client:
        own = [r for r in here if r.get("client_pid") == client[0]]
        if own:
            return own[0]["sid"]
    seen = {}
    here = [r for r in here if connected(config, r, seen) is not False]
    return here[0]["sid"] if len(here) == 1 else None


# ── tool events ──
def tool_record(data):
    """A small factual record of an edit or test run. Commands and output are never kept."""
    from .memory import now

    call = data.get("toolCall") or {}
    name = data.get("tool_name") or call.get("name") or ""
    args = data.get("tool_input") or call.get("args") or {}
    args = args if isinstance(args, dict) else {"command": str(args)}
    record = {"id": data.get("tool_use_id") or call.get("id") or "", "at": now().isoformat(timespec="seconds")}
    if name in EDIT_TOOLS:
        file = args.get("file_path") or args.get("notebook_path") or args.get("TargetFile") or args.get("path")
        if not file:
            patch = str(args.get("command") or args.get("input") or args.get("patch") or "")
            file = ", ".join(re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", patch, re.M)[:8])
        return {**record, "file": clean(file, 300)} if file else None
    if name in SHELL_TOOLS:
        command = str(args.get("command") or args.get("cmd") or args.get("CommandLine") or "")
        match = TEST_RE.search(command)
        if not match:
            return None
        response = data.get("tool_response")
        code = response.get("exit_code", response.get("exitCode")) if isinstance(response, dict) else None
        failed = (data.get("hook_event_name") == "PostToolUseFailure" or bool(data.get("error"))
                  or code not in (None, 0))
        piped = bool(re.search(r"[|;&]", command))
        result = "failed" if failed else ("ran (exit status not conclusive)" if piped else "exit 0")
        return {**record, "test": clean(match[1], 80), "result": result}
    return None


def spool(config, agent, sid, record):
    path = config.state / "spool" / (primary_path(config, agent, sid).stem + ".jsonl")
    with config.lock("spool-" + path.stem):
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, (json.dumps(record) + "\n").encode())
        finally:
            os.close(descriptor)


def drain(config, record):
    """Fold spooled events into a record. Returns the work file: delete it only after saving."""
    primary = primary_path(config, record["agent"], record["sid"])
    if load_json(primary, {}).get("project_id") not in (None, record["project_id"]):
        return None
    path = config.state / "spool" / (primary.stem + ".jsonl")
    work = path.with_suffix(".draining")
    if not work.exists():
        try:
            with config.lock("spool-" + path.stem):
                os.replace(path, work)
        except FileNotFoundError:
            return None
    for line in work.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if item.get("id") and item["id"] in record["seen"]:
            continue
        record["seen"] = (record["seen"] + [item.get("id")])[-300:]
        if item.get("file") and item["file"] not in record["files"]:
            record["files"] = (record["files"] + [item["file"]])[-60:]
        if item.get("test"):
            record["tests"] = (record["tests"] + [
                {"cmd": item["test"], "result": item["result"], "at": item["at"]}])[-12:]
        record["last_work_at"] = item["at"]
    return work


def commit(work: Path | None):
    if work:
        work.unlink(missing_ok=True)


def save(config, record):
    atomic(record_path(config, record["agent"], record["sid"], record["project_id"]), json.dumps(record, indent=1),
           durable=False)
