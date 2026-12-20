#!/usr/bin/env python3
"""Run the real `claude` and `codex` binaries against a scripted model on 127.0.0.1.

No login and no API charges: throwaway HOME, fake key, loopback base URL. `leafbaton setup` writes the
client configuration, so the installer is tested too. This shows that the clients load the server, call
its tools and run hooks. It says nothing about whether a real model follows the instructions.

    python3 tests/real_clients.py claude
    python3 tests/real_clients.py codex
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
PLAN, LOG, RESULTS = [], [], []  # scripted tool calls, request bodies received, check outcomes


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, kind, body):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        self.send("application/json", '{"data":[],"models":[]}')

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        if "count_tokens" in self.path:
            return self.send("application/json", '{"input_tokens":10}')
        LOG.append(request)
        code_mode = any(isinstance(i, dict) and i.get("type") == "additional_tools" for i in request.get("input", []))
        step = PLAN.pop(0) if PLAN and (request.get("tools") or code_mode) else None
        if "/responses" in self.path:
            return self.responses_api(request, step)
        events = [("message_start", {"message": {
            "id": "msg_1", "type": "message", "role": "assistant", "model": request.get("model"), "content": [],
            "stop_reason": None, "usage": {"input_tokens": 10, "output_tokens": 1}}})]
        if step:
            block = {"type": "tool_use", "id": f"toolu_{len(LOG)}", "name": step[0], "input": {}}
            delta = {"type": "input_json_delta", "partial_json": json.dumps(step[1])}
        else:
            block, delta = {"type": "text", "text": ""}, {"type": "text_delta", "text": "stub done"}
        events += [("content_block_start", {"index": 0, "content_block": block}),
                   ("content_block_delta", {"index": 0, "delta": delta}), ("content_block_stop", {"index": 0}),
                   ("message_delta", {"delta": {"stop_reason": "tool_use" if step else "end_turn"},
                                      "usage": {"output_tokens": 5}}),
                   ("message_stop", {})]
        self.stream(events)

    def responses_api(self, request, step):
        item = {"type": "message", "role": "assistant", "id": "m1",
                "content": [{"type": "output_text", "text": "stub done"}]}
        if step:
            name, arguments = step
            item = {"type": "function_call", "id": "fc1", "call_id": f"call_{len(LOG)}", "name": name,
                    "arguments": json.dumps(arguments)}
            if not request.get("tools"):  # code mode: MCP tools are called from the exec tool
                item = {"type": "custom_tool_call", "id": "ct1", "call_id": f"call_{len(LOG)}", "name": "exec",
                        "input": f"text(await tools.mcp__leafbaton__{name}({json.dumps(arguments)}));"}
        usage = {"input_tokens": 10, "input_tokens_details": None, "output_tokens": 5,
                 "output_tokens_details": None, "total_tokens": 15}
        self.stream([("response.created", {"response": {"id": "r1"}}),
                     ("response.output_item.done", {"output_index": 0, "item": item}),
                     ("response.completed", {"response": {"id": "r1", "usage": usage, "output": [item]}})])

    def stream(self, events):
        self.send("text/event-stream",
                  "".join(f"event: {t}\ndata: {json.dumps({'type': t, **d})}\n\n" for t, d in events))


def check(label, ok, detail=""):
    RESULTS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}" + ("" if ok else f"  :: {str(detail)[-700:]}"))


class Fixture:
    def __init__(self):
        base = Path.home() / ".cache/leafbaton-realclients"  # Codex refuses a CODEX_HOME under /tmp
        base.mkdir(parents=True, exist_ok=True)
        self.dir = Path(tempfile.mkdtemp(dir=base))
        self.home, self.project = self.dir / "home", self.dir / "root/redorbit"
        for folder in (self.home, self.project):
            folder.mkdir(parents=True)
        git = ["git", "-C", str(self.project), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.project)], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True)
        # Minimal environment: nothing from the real HOME or a surrounding agent session leaks in.
        self.env = {"PATH": os.environ["PATH"], "HOME": str(self.home), "PYTHONPATH": str(SRC), "LANG": "C.UTF-8",
                    "TERM": "dumb"}

    def leafbaton(self, *args, stdin=""):
        return subprocess.run([sys.executable, "-m", "leafbaton", *args], input=stdin, env=self.env, check=True,
                              capture_output=True, text=True, timeout=30).stdout

    def state(self):
        files = list((self.home / ".local/state/leafbaton/projects").glob("*.json"))
        return json.loads(files[0].read_text()) if files else {}

    def sessions(self):
        return [json.loads(p.read_text()) for p in (self.home / ".local/state/leafbaton/sessions").glob("*.json")]

    def run(self, command, **extra):
        return subprocess.run(command, env={**self.env, **extra}, cwd=self.project, capture_output=True, text=True,
                              timeout=60, stdin=subprocess.DEVNULL)


def claude(fx, url):
    extra = {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": "sk-ant-fake-local-test",
             "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_AUTOUPDATER": "1"}

    def turn(prompt, *more):
        return fx.run(["claude", "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
                       "--allowedTools", "mcp__leafbaton,Bash(python3 -m unittest:*)", *more], **extra)

    failing = "import unittest\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.fail()\n"
    project = str(fx.project)
    PLAN[:] = [("Write", {"file_path": str(fx.project / "test_a.py"), "content": failing}),
               ("Bash", {"command": "python3 -m unittest -q test_a", "description": "run test"}),
               ("mcp__leafbaton__save_checkpoint", {"path": project, "agent": "claude", "completed": ["phase A"],
                                                    "next_action": "Start phase B"}),
               ("mcp__leafbaton__search_memory", {"query": "phase"})]
    result = turn("please build phase A")
    reply = json.loads(result.stdout) if result.stdout.startswith("{") else {}
    session = reply.get("session_id", "")
    record = next((s for s in fx.sessions() if s["sid"] == session), {})
    check("client ran a full turn", reply.get("result") == "stub done", result.stdout + result.stderr)
    check("SessionStart context reached the model", "[Shared project memory: redorbit]" in json.dumps(LOG[:1]), LOG[:1])
    check("instruction block loaded", "Shared project memory (Leafbaton)" in json.dumps(LOG))
    check("MCP checkpoint persisted", fx.state().get("next_action") == "Start phase B", json.dumps(LOG)[-700:])
    check("prompt counted but its text not stored",
          record.get("prompts") == 1 and "please build" not in json.dumps(record), record)
    check("edited file recorded", any("test_a.py" in f for f in record.get("files", [])), record)
    check("failed test observed", any(t["result"] == "failed" for t in record.get("tests", [])), record)
    check("SessionEnd finalised", record.get("ended") is True, record)
    LOG.clear()
    result = turn("continue", "--resume", session)
    check("resume carries the next action", "Next action: Start phase B" in json.dumps(LOG), result.stdout)
    LOG.clear()
    turn("/compact", "--resume", session)
    record = next((s for s in fx.sessions() if s["sid"] == session), {})
    check("compaction fired the hooks", record.get("event") in ("SessionStart", "SessionEnd", "PreCompact"), record)
    LOG.clear()
    turn("after compaction", "--resume", session)
    check("context reaches the model after compaction", "Next action: Start phase B" in json.dumps(LOG))


def codex(fx, url):
    config = fx.home / ".codex/config.toml"
    server = config.read_text()
    approvals = "".join(f"[mcp_servers.leafbaton.tools.{t}]\napproval_mode = \"approve\"\n"
                        for t in ("get_context", "save_checkpoint"))
    config.write_text(
        'model = "gpt-6.2-sol"\nmodel_provider = "stub"\napproval_policy = "never"\nsandbox_mode = "workspace-write"\n'
        f'[model_providers.stub]\nname = "stub"\nbase_url = "{url}/v1"\nenv_key = "STUB_KEY"\nwire_api = "responses"\n'
        f'[projects.{json.dumps(str(fx.project))}]\ntrust_level = "trusted"\n{server}{approvals}')
    project = str(fx.project)
    fx.leafbaton("checkpoint", stdin=json.dumps(
        {"path": project, "agent": "claude", "session_id": "c1", "completed": ["phase A"],
         "next_action": "Start phase B"}))
    PLAN[:] = [("get_context", {"path": project, "agent": "codex"}),
               ("save_checkpoint", {"path": project, "agent": "codex", "based_on": 1, "completed": ["phase B"],
                                    "next_action": "Start phase C"}),
               ("write_note", {"project": "redorbit", "note": "Codex.md", "content": "from codex"})]
    result = fx.run(["codex", "exec", "--skip-git-repo-check", "continue the work"], STUB_KEY="fake")
    seen = json.dumps(LOG)
    check("client ran a full turn", "stub done" in result.stdout, result.stdout[-400:] + result.stderr)
    check("instruction block loaded", "Shared project memory (Leafbaton)" in seen)
    check("Codex received Claude's handoff over MCP", "Next action: Start phase B" in seen, seen[-700:] + result.stderr)
    check("Codex checkpoint persisted", fx.state().get("next_action") == "Start phase C", seen[-700:])
    check("an overwriting tool without approval was refused", not list(fx.dir.glob("**/Codex.md")), seen[-600:])
    check("untrusted hooks did not run", not any(s["agent"] == "codex" and s.get("context_given")
                                                 for s in fx.sessions()), fx.sessions())


def main(which):
    if not shutil.which(which):
        raise SystemExit(f"{which} is not installed")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fx = Fixture()
    try:
        fx.leafbaton("setup", "--yes", "--vault", str(fx.dir / "vault"), "--root", str(fx.dir / "root"),
                     "--agent", which)
        {"claude": claude, "codex": codex}[which](fx, f"http://127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
        if "--keep" in sys.argv:
            print("fixture:", fx.dir)
        else:
            shutil.rmtree(fx.dir, ignore_errors=True)
    print(f"{sum(RESULTS)}/{len(RESULTS)} passed")
    raise SystemExit(0 if RESULTS and all(RESULTS) else 1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "claude")
