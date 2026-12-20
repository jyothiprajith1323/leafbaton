"""Lifecycle adapters. They make no model calls, never block an agent and always exit 0."""
import json
import os
import re
import sys

from . import config as configuration
from . import context, memory, projects, render, sessions, system
from .storage import atomic, load_json

# Other names clients use for the same moments.
EVENTS = {"BeforeAgent": "UserPromptSubmit", "AfterAgent": "Stop", "AfterTool": "PostToolUse",
          "PreCompress": "PreCompact", "StopFailure": "interrupted", "Interrupt": "interrupted",
          "beforeSubmitPrompt": "UserPromptSubmit", "sessionStart": "SessionStart", "stop": "Stop",
          "sessionEnd": "SessionEnd", "preCompact": "PreCompact", "afterFileEdit": "PostToolUse"}


def note_runtime(config, agent, **what):
    """Observed execution, kept apart from configuration."""
    path = config.state / "runtime" / (f"{sessions.canonical(agent)}.json" if agent else "mcp.json")
    with config.lock("runtime"):
        data = load_json(path, {})
        for key, value in what.items():
            data[key] = {"at": memory.now().isoformat(timespec="seconds"), "what": str(value)[:80]}
        atomic(path, json.dumps(data), durable=False)


def verification_run():
    run_id = os.environ.get("LEAFBATON_VERIFY_RUN", "")
    return run_id if re.fullmatch(r"[0-9a-f]{32}", run_id) else None


def note_verification(config, *events):
    """Record only named observations for the launch that supplied this run ID."""
    run_id = verification_run()
    if not run_id or config.read_only:
        return
    path = config.state / "runtime" / f"verify-{run_id}.json"
    with config.lock("runtime"):
        data = load_json(path, {})
        data.update(dict.fromkeys(events, True))
        atomic(path, json.dumps(data), durable=False)


def handle(config, agent, event, data, cwd, sid):
    """Returns context to hand to the agent, or None."""
    event = EVENTS.get(event, event)
    if event in ("PostToolUse", "PostToolUseFailure"):
        record = sessions.tool_record(data)
        if record and projects.resolve(config, cwd):
            sessions.spool(config, agent, sid, record)
        return None
    if agent == "agy" and event == "PreInvocation" and data.get("invocationNum") != 0:
        return None
    primary = sessions.primary_path(config, agent, sid)
    known = load_json(primary, {})
    starting = event in ("SessionStart", "UserPromptSubmit", "PreInvocation")
    # A session keeps the project it began in, even if the agent changes directory later.
    if known and event != "SessionStart":
        project = projects.get(config, known["project"])
    else:
        project = projects.locate(config, cwd, create=starting)
    if not project:
        return None
    reply = None
    with config.lock("p-" + project.id):
        record = load_json(primary, {}) or sessions.new_record(project, agent, sid)
        stamp = memory.now().isoformat(timespec="seconds")
        record.update(last_at=stamp, last_event_at=stamp, event=event, ended=False)
        client = system.client_process(agent)
        if client:
            record.update(client_pid=client[0], client_start=client[1])
        work = None
        if event == "SessionStart":
            record["source"] = str(data.get("source") or "")[:20]
            record.update(projects.git_facts(project.top))
            reply = context.build(config, project, sid)
            record.update(seen_rev=memory.state(config, project.id)["rev"], context_given=stamp)
        elif event in ("UserPromptSubmit", "PreInvocation"):
            record["prompts"] += 1
            if not record.get("context_given"):
                reply = context.build(config, project, sid)
                record.update(seen_rev=memory.state(config, project.id)["rev"], context_given=stamp)
        else:
            work = sessions.drain(config, record)
            if event == "SessionEnd":
                record["ended"] = True
            elif data.get("terminationReason") in ("USER_CANCELED", "ERROR"):
                record["event"] = "interrupted"
            record.update(projects.git_facts(project.top))
        sessions.save(config, record)
        sessions.commit(work)
        if event not in ("SessionStart", "UserPromptSubmit", "PreInvocation"):
            if record.get("files") or record.get("tests") or record.get("checkpoint_at"):
                render.render_session(config, project, record)
            render.render_project(config, project)
    if event not in ("UserPromptSubmit", "PreInvocation"):
        render.render_dashboard(config)
    return reply


def reply_format(agent, event, reply):
    """Each client's way of receiving context. None means print nothing."""
    if agent == "agy":
        return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": reply}}]} if reply else {})
    if not reply:
        # Codex rejects a silent Stop hook; Gemini and Cursor expect JSON on every event.
        if agent in ("gemini", "cursor") or (agent == "codex" and EVENTS.get(event, event) == "Stop"):
            return "{}"
        return None
    name = "UserPromptSubmit" if EVENTS.get(event, event) == "UserPromptSubmit" else "SessionStart"
    if agent == "cursor":
        return json.dumps({"additional_context": reply})
    if agent in ("codex", "gemini"):
        # Plain text starting with "[" is read as broken JSON by these clients and dropped.
        return json.dumps({"hookSpecificOutput": {"hookEventName": event if agent == "gemini" else name,
                                                  "additionalContext": reply}})
    return reply


def run(agent, event=None, stdin=None, stdout=None):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    raw = stdin.read(4_000_000)
    reply = settings = None
    generated = False
    try:
        settings = configuration.load()
        if settings.disabled or settings.read_only:
            return 0
        data = json.loads(raw)
        if "cursor_version" in data:  # Cursor also runs hooks installed for Claude Code
            agent = "cursor"
        event = event or data.get("hook_event_name") or data.get("hookEventName") or "SessionStart"
        roots = data.get("workspacePaths") or data.get("workspace_roots") or [""]
        cwd = data.get("cwd") or roots[0]
        sid = str(data.get("session_id") or data.get("conversationId") or data.get("conversation_id") or "unknown")
        if cwd:
            kind = EVENTS.get(event, event)
            if kind in ("PostToolUse", "PostToolUseFailure") and verification_run():
                if projects.resolve(settings, cwd):
                    note_verification(settings, "client_tool_observed")
                return 0
            reply = handle(settings, agent, event, data, cwd, sid)
            if kind != "PostToolUse" and projects.resolve(settings, cwd):
                note_runtime(settings, agent, hook_ok=kind)
                if kind == "SessionStart":
                    note_verification(settings, "startup_hook_ran")
                if reply:
                    generated = True
                    note_verification(settings, "context_generated")
    except configuration.NotConfigured:
        pass
    except Exception as error:  # a hook must never get in an agent's way
        print(f"leafbaton: {type(error).__name__}", file=sys.stderr)
        if settings:
            try:
                note_runtime(settings, agent, hook_error=type(error).__name__)
            except OSError:
                pass
    finally:
        out = reply_format(agent, event, reply)
        if out:
            try:
                print(out, file=stdout, flush=True)
                if generated:
                    note_verification(settings, "context_emitted")
            except OSError:
                pass
    return 0
