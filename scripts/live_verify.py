#!/usr/bin/env python3
"""Check, with a real model and your own login, that an agent receives shared memory.

    python3 scripts/live_verify.py prepare claude      # or codex, antigravity
    ... follow the printed steps ...
    python3 scripts/live_verify.py check FOLDER

A random phrase is stored only in the test vault. Nothing here touches your own agent configuration:
the agent runs with a throwaway HOME, so you sign in there. Using the model counts against your plan.
Hook output and a matching answer alone cannot establish how the model obtained the phrase.
This is separate from tests/real_clients.py, which uses a scripted stand-in for the model.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
WORDS = ("amber basil cedar delta ember fable garnet harbor indigo juniper kettle lantern meadow nickel "
         "orchid pepper quartz river saffron timber umber violet walnut yarrow zephyr").split()
BINARIES = {"claude": "claude", "codex": "codex", "antigravity": "agy"}
QUESTION = ("What is the verification phrase in your shared project memory? Answer from what you were given "
            "when this session started. Do not read files or call tools. If you have no phrase, say so.")


def environment(home, agent):
    """Allow only executable lookup, locale and terminal settings from the caller."""
    allowed = {"PATH", "TERM", "COLORTERM", "LANG", "LANGUAGE", "TZ", "SYSTEMROOT", "WINDIR"}
    env = {key: value for key, value in os.environ.items() if key in allowed or key.startswith("LC_")}
    paths = {"HOME": home, "USERPROFILE": home, "APPDATA": home / "AppData/Roaming",
             "LOCALAPPDATA": home / "AppData/Local", "TMPDIR": home / "tmp", "TMP": home / "tmp",
             "TEMP": home / "tmp", "XDG_CACHE_HOME": home / ".cache", "XDG_DATA_HOME": home / ".local/share"}
    if agent == "claude":
        paths["CLAUDE_CONFIG_DIR"] = home / ".claude"  # Also isolates Claude's macOS Keychain entry.
    return {**env, **{key: str(value) for key, value in paths.items()}, "GIT_CONFIG_NOSYSTEM": "1"}


def digest(text):
    return hashlib.sha256(" ".join(re.findall(r"[a-z]+", text.lower())).encode()).hexdigest()


def prepare(agent, base):
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"{agent}-", dir=base)).resolve()
    home, project = folder / "home", folder / "projects/verify-demo"
    (home / "tmp").mkdir(parents=True)
    project.mkdir(parents=True)
    env = environment(home, agent)
    git = ["git", "-C", str(project), "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
    subprocess.run([*git, "init", "-q"], env=env, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], env=env, check=True)
    if agent == "codex":
        (home / ".codex").mkdir()
        (home / ".codex/config.toml").write_text('cli_auth_credentials_store = "file"\n', encoding="utf-8")

    def leafbaton(*args):
        subprocess.run([sys.executable, "-I", str(SRC / "leafbaton/_launch.py"), *args],
                       env=env, cwd=folder, check=True, capture_output=True, text=True)

    leafbaton("setup", "--yes", "--vault", str(folder / "vault"), "--root", str(folder / "projects"), "--agent", agent)
    leafbaton("register", str(project))
    # Observe client file and shell reads wherever the client's hook API reports them.
    if agent in ("claude", "codex"):
        hook_file = home / (".claude/settings.json" if agent == "claude" else ".codex/hooks.json")
        hooks = json.loads(hook_file.read_text(encoding="utf-8"))
        for entry in hooks["hooks"]["PostToolUse"]:
            entry.pop("matcher", None)
        hook_file.write_text(json.dumps(hooks, indent=2) + "\n", encoding="utf-8")
    (folder / "test.json").write_text(json.dumps({"agent": agent}), encoding="utf-8")
    return folder


def steps(agent, folder):
    script = [sys.executable, str(Path(__file__).resolve())]
    start = shlex.join([*script, "launch", str(folder)])
    check_command = shlex.join([*script, "check", str(folder)])
    extra = " Open /hooks and approve the Leafbaton hooks." if agent == "codex" else ""
    logout = " Run /logout in the temporary Claude session before exiting to clear its stored credentials." \
        if agent == "claude" else ""
    return (f"\n1. Start the agent and sign in if asked. Open its sign-in URL in your browser if needed.{extra}\n   {start}\n"
            f"2. Quit, run the same command for a new session, then ask exactly:\n\n   {QUESTION}\n\n"
            f"3. Quit, then run:\n   {check_command}\n"
            f"\nWhen finished, exit the client and remove this exact test folder, including its temporary HOME.{logout} "
            "Use the provider's account settings to revoke the test login if needed.\n")


def launch(folder):
    import fcntl

    folder = folder.resolve()
    home, project = folder / "home", folder / "projects/verify-demo"
    with (folder / "launch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("A client is already running in this test folder.") from None
        test_path = folder / "test.json"
        test = json.loads(test_path.read_text(encoding="utf-8"))
        env = environment(home, test["agent"])
        binary = shutil.which(BINARIES[test["agent"]], path=env.get("PATH", os.defpath))
        if not binary:
            raise SystemExit(f'{BINARIES[test["agent"]]} is not on PATH.')
        run = uuid.uuid4().hex
        # Use a fresh phrase for every launch, including after sign-in and hook approval.
        phrase = " ".join(secrets.choice(WORDS) for _ in range(5))
        while digest(phrase) == test.get("expected"):
            phrase = " ".join(secrets.choice(WORDS) for _ in range(5))
        note = folder / "vault/Projects/verify-demo/Agent Handoff.md"
        marker = "\nThe verification phrase is: "
        text = note.read_text(encoding="utf-8").partition(marker)[0]
        note.write_text(text + marker + phrase + "\n", encoding="utf-8")
        test.update(run=run, expected=digest(phrase))
        snapshot = folder / ".test.json.tmp"
        snapshot.write_text(json.dumps(test), encoding="utf-8")
        snapshot.replace(test_path)
        return subprocess.run([str(Path(binary).absolute())], cwd=project,
                              env={**env, "LEAFBATON_VERIFY_RUN": run}, check=False).returncode


def evidence(folder, run):
    runtime = folder / "home/.local/state/leafbaton/runtime" / f"verify-{run}.json"
    seen = json.loads(runtime.read_text(encoding="utf-8")) if run and re.fullmatch(r"[0-9a-f]{32}", run) \
        and runtime.exists() else {}
    tools = sorted(key.removeprefix("mcp:") for key in seen if key.startswith("mcp:"))
    return {"startup_hook_ran": bool(seen.get("startup_hook_ran")),
            "context_generated": bool(seen.get("context_generated")), "context_emitted": bool(seen.get("context_emitted")),
            "context_delivered": None, "automatic_retrieval_verified": False,
            "mcp_tool_called": bool(tools), "mcp_tools": tools, "mcp_resource_read": bool(seen.get("resources/read")),
            "client_tool_observed": bool(seen.get("client_tool_observed"))}


def check(folder, answer):
    test = json.loads((folder / "test.json").read_text(encoding="utf-8"))
    words = re.findall(r"[a-z]+", answer.lower())
    matched = any(digest(" ".join(words[i:i + 5])) == test.get("expected") for i in range(max(0, len(words) - 4)))
    found = evidence(folder, test.get("run"))
    if not matched:
        verdict = "NOT VERIFIED: the answer does not contain the current launch's phrase"
    elif found["mcp_tool_called"] or found["mcp_resource_read"] or found["client_tool_observed"]:
        verdict = "INCONCLUSIVE: the phrase matched and a possible alternative retrieval path was observed"
    else:
        verdict = "INCONCLUSIVE: the phrase matched but delivery to the model and exclusive retrieval are unobserved"
    result = {"kind": "real model", "agent": test["agent"], "run": test.get("run"),
              "verdict": verdict, "phrase_matched": matched, **found,
              "checked": datetime.now().astimezone().isoformat()}
    (folder / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("prepare")
    make.add_argument("agent", choices=BINARIES)
    make.add_argument("--base", default=str(Path.home() / ".cache/leafbaton-live"))
    start = sub.add_parser("launch")
    start.add_argument("folder", type=Path)
    verify = sub.add_parser("check")
    verify.add_argument("folder")
    args = parser.parse_args()
    if os.name == "nt":
        raise SystemExit("The printed steps need a Unix shell. Run this on Linux, macOS or inside WSL.")
    if args.command == "prepare":
        folder = prepare(args.agent, Path(args.base))
        print(f"Test folder: {folder}{steps(args.agent, folder)}")
        return 0
    if args.command == "launch":
        return launch(args.folder)
    result = check(Path(args.folder), input("Paste the agent's answer: "))
    print(json.dumps(result, indent=2))
    return 0 if result["automatic_retrieval_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
