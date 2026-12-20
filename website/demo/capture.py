#!/usr/bin/env python3
"""Capture what really happens in a three-step handoff, for the demonstration video.

Real Claude Code and Codex CLI run against the scripted stand-in model from tests/real_clients.py
(no login, no charges); the third step uses the official MCP Python SDK client. Everything shown in the
video comes from the saved transcript: what each client received, sent, and what landed in the vault.

    python3 website/demo/capture.py SDK_PYTHON       # an interpreter that has the `mcp` package
"""
import json
import re
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "tests"))
import real_clients as rc  # noqa: E402

SDK_CLIENT = '''
import asyncio, json, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
async def main():
    server = StdioServerParameters(command=sys.argv[1], args=["-m", "leafbaton", "mcp"])
    server.env = json.loads(sys.argv[3])
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        print((await session.call_tool("get_context", {"path": sys.argv[2]})).content[0].text)
asyncio.run(main())
'''
FIRST = {"objective": "A small task manager CLI", "completed": ["JSON task store with atomic writes", "add, list, done"],
         "decisions": ["Store tasks as JSON with a schema version"], "problems": ["No locking between writers"],
         "next_action": "Add priorities and due dates"}
SECOND = {"completed": ["Priority and due date fields", "Schema migration from version 1"],
          "next_action": "Sort by priority, then due date"}


def context_in(request):
    """The shared-memory block exactly as it appeared in a model request."""
    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for item in value.values():
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)

    for text in strings(request):
        at = text.find("[Shared project memory:")
        if at >= 0:
            return text[at:].split("Before stopping after meaningful work")[0].strip()
    raise SystemExit("no shared memory block reached the model")


def main(sdk_python):
    server = ThreadingHTTPServer(("127.0.0.1", 0), rc.Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    fx = rc.Fixture()
    project = str(fx.project)
    fx.leafbaton("setup", "--yes", "--vault", str(fx.dir / "vault"), "--root", str(fx.dir / "root"),
                 "--agent", "claude", "--agent", "codex")
    rc.configure_codex(fx, url)
    rc.trust_codex_hooks(fx)
    claude_env = {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": "sk-ant-fake-local-test",
                  "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1"}

    rc.PLAN[:] = [("mcp__leafbaton__save_checkpoint", {"path": project, "agent": "claude", **FIRST})]
    fx.run(["claude", "-p", "Start the RedOrbit project", "--output-format", "json", "--allowedTools",
            "mcp__leafbaton"], **claude_env)
    assert fx.state()["next_action"] == FIRST["next_action"]

    rc.LOG.clear()
    rc.PLAN[:] = [("save_checkpoint", {"path": project, "agent": "codex", "based_on": 1, **SECOND})]
    fx.run(["codex", "exec", "--skip-git-repo-check", "Continue the project"], STUB_KEY="fake")
    codex_received = context_in(rc.LOG[0])
    assert fx.state()["next_action"] == SECOND["next_action"]

    third = subprocess.run([sdk_python, "-c", SDK_CLIENT, sys.executable, project, json.dumps(fx.env)],
                           capture_output=True, text=True, timeout=60, check=True)
    sdk_received = json.loads(third.stdout)["context"].split("Before stopping")[0].strip()
    note = (fx.dir / "vault/Projects/redorbit/State.md").read_text(encoding="utf-8").split("<!-- leafbaton:end")[0]
    versions = {name: subprocess.run([name, "--version"], capture_output=True, text=True).stdout.strip()
                for name in ("claude", "codex")}
    server.shutdown()
    transcript = {"versions": versions, "claude_saved": FIRST, "codex_received": codex_received,
                  "codex_saved": SECOND, "sdk_received": sdk_received, "state_note": note.strip()}
    text = json.dumps(transcript, indent=2)
    text = text.replace(str(fx.dir / "root"), "~/projects").replace(str(Path.home()), "~")
    text = re.sub(r"session_id=[0-9a-f-]{8,}", "session_id=…", text)
    text = re.sub(r"`[0-9a-f]{8}-[0-9a-f]{4}`", "`…`", text)
    text = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f-]{4,}", "…", text)
    (HERE / "transcript.json").write_text(text + "\n", encoding="utf-8")
    print("captured", HERE / "transcript.json", "fixture:", fx.dir)


if __name__ == "__main__":
    main(sys.argv[1])
