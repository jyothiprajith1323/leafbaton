#!/usr/bin/env python3
"""Check, with a real model and your own login, that an agent receives shared memory.

    python3 scripts/live_verify.py prepare claude      # or codex, antigravity
    ... follow the printed steps ...
    python3 scripts/live_verify.py check FOLDER

A random phrase is stored only in the test vault. Nothing here touches your own agent configuration:
the agent runs with a throwaway HOME, so you sign in there. Using the model counts against your plan.
This is separate from tests/real_clients.py, which uses a scripted stand-in for the model.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
WORDS = ("amber basil cedar delta ember fable garnet harbor indigo juniper kettle lantern meadow nickel "
         "orchid pepper quartz river saffron timber umber violet walnut yarrow zephyr").split()
BINARIES = {"claude": "claude", "codex": "codex", "antigravity": "agy"}
QUESTION = ("What is the verification phrase in your shared project memory? Answer from what you were given "
            "when this session started. Do not read files or call tools. If you have no phrase, say so.")


def environment(home):
    """The caller's environment minus everything that could point an agent at real configuration."""
    drop = ("CLAUDE", "CODEX", "ANTHROPIC", "OPENAI", "LEAFBATON", "XDG_", "COPILOT", "GEMINI")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    windows = {"USERPROFILE": home, "APPDATA": home / "AppData/Roaming", "LOCALAPPDATA": home / "AppData/Local"}
    return {**env, "HOME": str(home), **{k: str(v) for k, v in windows.items()}, "PYTHONPATH": str(SRC)}


def digest(text):
    return hashlib.sha256(" ".join(re.findall(r"[a-z]+", text.lower())).encode()).hexdigest()


def prepare(agent, base):
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"{agent}-", dir=base)).resolve()
    home, project = folder / "home", folder / "projects/verify-demo"
    home.mkdir()
    project.mkdir(parents=True)
    git = ["git", "-C", str(project), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
    subprocess.run(["git", "init", "-q", str(project)], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True)
    env = environment(home)

    def leafbaton(*args):
        subprocess.run([sys.executable, "-m", "leafbaton", *args], env=env, check=True, capture_output=True, text=True)

    leafbaton("setup", "--yes", "--vault", str(folder / "vault"), "--root", str(folder / "projects"), "--agent", agent)
    leafbaton("register", str(project))
    phrase = " ".join(secrets.choice(WORDS) for _ in range(5))
    with (folder / "vault/Projects/verify-demo/Agent Handoff.md").open("a", encoding="utf-8") as handle:
        handle.write(f"\nThe verification phrase is: {phrase}\n")
    (folder / "test.json").write_text(json.dumps(
        {"agent": agent, "expected": digest(phrase), "created": datetime.now().astimezone().isoformat()}))
    return folder


def steps(agent, folder):
    home, project = folder / "home", folder / "projects/verify-demo"
    unset = " ".join(f"-u {name}" for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME",
                                             "ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "OPENAI_API_KEY", "OPENAI_BASE_URL"))
    start = f'cd "{project}" && env {unset} HOME="{home}" {BINARIES[agent]}'
    extra = {"codex": "   Then run /hooks, approve the Leafbaton hooks, and quit.\n",
             "claude": "   Sign in if asked, then quit.\n",
             "antigravity": "   Sign in if asked, then quit.\n"}[agent]
    return (f"\n1. Start the agent with the throwaway HOME:\n   {start}\n{extra}"
            f"2. Start it again (a NEW session) with the same command and ask exactly:\n\n   {QUESTION}\n\n"
            f"3. Quit, then run:\n   python3 {Path(__file__).resolve()} check \"{folder}\"\n"
            "\nThe folder holds your test login afterwards. Delete it when you are done.\n")


def evidence(folder, agent):
    local = "AppData/Local/leafbaton/state" if os.name == "nt" else ".local/state/leafbaton"
    state = folder / "home" / local
    name = {"antigravity": "agy"}.get(agent, agent)
    runtime = state / "runtime" / f"{name}.json"
    seen = json.loads(runtime.read_text()) if runtime.exists() else {}
    records = [json.loads(p.read_text()) for p in (state / "sessions").glob(f"{name}-*.json")]
    return {"hook_ran": "hook_ok" in seen, "context_injected": any(r.get("context_given") for r in records),
            "mcp_tool_called": "mcp_ok" in seen}


def check(folder, answer):
    test = json.loads((folder / "test.json").read_text())
    words = re.findall(r"[a-z]+", answer.lower())
    matched = any(digest(" ".join(words[i:i + 5])) == test["expected"] for i in range(max(0, len(words) - 4)))
    found = evidence(folder, test["agent"])
    if matched and found["context_injected"] and not found["mcp_tool_called"]:
        verdict = "VERIFIED: the phrase arrived through automatic context"
    elif matched and found["mcp_tool_called"]:
        verdict = "PARTIAL: the phrase is right, but a tool was called, so automatic context is not proven"
    elif matched:
        verdict = "INCONCLUSIVE: the phrase is right but no injected context was recorded (was a file read?)"
    else:
        verdict = "NOT VERIFIED: the answer does not contain the phrase"
    result = {"kind": "real model", "agent": test["agent"], "verdict": verdict, "phrase_matched": matched, **found,
              "client": client_version(test["agent"]), "checked": datetime.now().astimezone().isoformat()}
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def client_version(agent):
    binary = shutil.which(BINARIES[agent])
    if not binary:
        return None
    try:
        return subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()[:60]
    except (OSError, subprocess.TimeoutExpired):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("prepare")
    make.add_argument("agent", choices=BINARIES)
    make.add_argument("--base", default=str(Path.home() / ".cache/leafbaton-live"))
    verify = sub.add_parser("check")
    verify.add_argument("folder")
    args = parser.parse_args()
    if os.name == "nt":
        raise SystemExit("The printed steps need a Unix shell. Run this on Linux, macOS or inside WSL.")
    if args.command == "prepare":
        folder = prepare(args.agent, Path(args.base))
        print(f"Test folder: {folder}{steps(args.agent, folder)}")
        return 0
    result = check(Path(args.folder), input("Paste the agent's answer: "))
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"].startswith("VERIFIED") else 1


if __name__ == "__main__":
    raise SystemExit(main())
