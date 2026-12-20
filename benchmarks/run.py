#!/usr/bin/env python3
"""Reproducible measurements on synthetic vaults.

    python3 benchmarks/run.py --notes 100 1000 10000 --workdir ~/.cache/leafbaton-bench

Put --workdir on a real disk: a RAM-backed /tmp makes every number look better.
"""
import argparse
import json
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))
WORDS = ("parser cache migration schema index handoff retry latency token review deploy queue lock "
         "config render session project decision blocker test build release api client server").split()


def rss_mb(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmRSS"):
            return int(line.split()[1]) / 1024


def timed(function, repeat=5):
    samples = []
    for _ in range(repeat):
        start = time.perf_counter()
        function()
        samples.append((time.perf_counter() - start) * 1000)
    return {"median_ms": round(statistics.median(samples), 1), "max_ms": round(max(samples), 1), "runs": repeat}


class Client:
    def __init__(self, env):
        self.process = subprocess.Popen([sys.executable, "-m", "leafbaton", "mcp"], env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True)
        self.number = 0
        self.call("initialize", {"protocolVersion": "2025-06-18"})

    def call(self, method, params=None):
        self.number += 1
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.number, "method": method,
                                             "params": params or {}}) + "\n")
        self.process.stdin.flush()
        reply = json.loads(self.process.stdout.readline())
        if "error" in reply or reply["result"].get("isError"):
            raise RuntimeError(json.dumps(reply)[:400])
        return reply["result"]

    def tool(self, name, **arguments):
        return self.call("tools/call", {"name": name, "arguments": arguments})

    def close(self):
        self.process.stdin.close()
        self.process.wait(timeout=30)


def run(size, workdir):
    base = workdir / f"v{size}"
    shutil.rmtree(base, ignore_errors=True)
    env = {**os.environ, "PYTHONPATH": str(SRC), "LEAFBATON_CONFIG_DIR": str(base / "config")}
    os.environ["LEAFBATON_CONFIG_DIR"] = env["LEAFBATON_CONFIG_DIR"]
    from leafbaton import config, projects, render

    settings = config.write({"vault": str(base / "vault"), "roots": [str(base / "root")], "state": str(base / "state")})
    random.seed(size)
    names = [f"project-{i}" for i in range(10)]
    for name in names:
        folder = base / "root" / name
        folder.mkdir(parents=True)
        # Real projects are git repositories, and building context asks git for branch and commit.
        git = ["git", "-C", str(folder), "-c", "user.name=b", "-c", "user.email=b@b.invalid"]
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "start"], check=True)
        projects.locate(settings, base / "root" / name)
    for number in range(size):
        folder = base / "vault/Projects" / names[number % 10] / "Notes"
        folder.mkdir(exist_ok=True)
        body = "\n\n".join(" ".join(random.choices(WORDS, k=40)) for _ in range(5))
        (folder / f"note-{number:05d}.md").write_text(f"# Note {number}\n\n{body}\n\nunique{number}\n")
    os.sync()

    def start_and_stop():
        Client(env).close()

    result = {"notes": size}
    result["server_start_to_initialized"] = timed(start_and_stop)
    client = Client(env)
    client.tool("save_checkpoint", project="project-0", agent="bench", completed=["seed"], next_action="measure")
    first = time.perf_counter()
    client.tool("search_memory", query=f"unique{size - 1}")
    result["first_search_builds_index_ms"] = round((time.perf_counter() - first) * 1000)
    result["search"] = timed(lambda: client.tool("search_memory", query="migration schema retry"), 7)
    result["get_context"] = timed(lambda: client.tool("get_context", project="project-0"), 7)
    counter = iter(range(1000))
    result["save_checkpoint"] = timed(lambda: client.tool(
        "save_checkpoint", project="project-0", agent="bench", completed=[f"step {next(counter)}"]), 7)
    payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "bench-hook",
                          "cwd": str(base / "root/project-0")})
    result["session_start_hook"] = timed(lambda: subprocess.run(
        [sys.executable, "-m", "leafbaton", "hook", "claude"], input=payload, env=env, check=True,
        capture_output=True, text=True), 7)
    result["server_rss_mb"] = round(rss_mb(client.process.pid), 1)
    ticks = os.sysconf("SC_CLK_TCK")

    def cpu():
        fields = Path(f"/proc/{client.process.pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / ticks

    before = cpu()
    time.sleep(10)
    result["idle_cpu_seconds_over_10s"] = round(cpu() - before, 3)
    client.close()
    result["render_dashboard"] = timed(lambda: render.render_dashboard(settings))
    result["verify_whole_vault"] = timed(lambda: render.verify(settings), 1)

    def writer(index):
        writer_client = Client(env)
        for entry in range(15):
            writer_client.tool("write_note", project="project-1", note="Shared.md", content=f"w{index}-{entry:02d}\n")
        writer_client.close()

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(writer, range(3)))
    text = (base / "vault/Projects/project-1/Shared.md").read_text()
    result["concurrent_appends"] = {"writers": 3, "written": 45,
                                    "preserved": sum(f"w{i}-{n:02d}" in text for i in range(3) for n in range(15))}
    shutil.rmtree(base)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--notes", type=int, nargs="+", default=[100, 1000])
    parser.add_argument("--workdir", default=str(Path.home() / ".cache/leafbaton-bench"))
    parser.add_argument("--out")
    args = parser.parse_args()
    workdir = Path(args.workdir).expanduser()
    workdir.mkdir(parents=True, exist_ok=True)
    memory = next(int(x.split()[1]) // 1024 for x in Path("/proc/meminfo").read_text().splitlines()
                  if x.startswith("MemTotal"))
    report = {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine(),
              "cpus": os.cpu_count(), "memory_mb": memory, "results": []}
    for size in args.notes:
        report["results"].append(run(size, workdir))
        print(json.dumps(report["results"][-1]), flush=True)
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
