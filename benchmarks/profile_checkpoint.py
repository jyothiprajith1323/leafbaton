#!/usr/bin/env python3
"""Where does a checkpoint spend its time, including the slow tail?

    python3 benchmarks/profile_checkpoint.py --notes 100 10000 --sessions 0 300 --samples 300

Runs `save_checkpoint` in-process against a synthetic vault and times each part of every call.
Also measures a bare write+fsync on the same disk: no durable write can be faster than that.
"""
import argparse
import contextlib
import json
import os
import random
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))


def quantiles(samples):
    ordered = sorted(samples)
    pick = lambda q: round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 1)  # nearest rank
    return {"p50": pick(0.50), "p95": pick(0.95), "p99": pick(0.99), "max": round(ordered[-1], 1)}


def fsync_floor(folder, count):
    samples = []
    for number in range(count):
        start = time.perf_counter()
        with open(folder / "floor.tmp", "w") as handle:
            handle.write("x" * 4096 + str(number))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(folder / "floor.tmp", folder / "floor")
        samples.append((time.perf_counter() - start) * 1000)
    return quantiles(samples)


def build(base, notes, extra_sessions):
    os.environ["LEAFBATON_CONFIG_DIR"] = str(base / "config")
    from leafbaton import config, projects, sessions

    settings = config.write({"vault": str(base / "vault"), "roots": [str(base / "root")], "state": str(base / "state")})
    random.seed(notes)
    every = []
    for index in range(10):
        folder = base / "root" / f"project-{index}"
        folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        every.append(projects.locate(settings, folder))
    for number in range(notes):
        target = base / "vault/Projects" / f"project-{number % 10}" / "Notes"
        target.mkdir(exist_ok=True)
        (target / f"note-{number:05d}.md").write_text(f"# Note {number}\n\n" + "lorem ipsum " * 100)
    # Older sessions that never said goodbye: closed terminals, crashes, clients without an end event.
    for number in range(extra_sessions):
        record = sessions.new_record(every[number % 10], "claude", f"old-{number:05d}")
        record.update(event="Stop", last_event_at=record["last_at"])
        sessions.save(settings, record)
    os.sync()
    return settings


def profile(notes, extra_sessions, samples, workdir):
    base = workdir / f"p{notes}-{extra_sessions}"
    if base.exists():
        shutil.rmtree(base)  # only ever a folder this script made
    settings = build(base, notes, extra_sessions)
    from leafbaton import memory, render

    spent = defaultdict(float)

    def timed(name, function):
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                spent[name] += (time.perf_counter() - start) * 1000

        return wrapper

    originals = (os.fsync, render.render_session, render.render_project, render.render_dashboard)
    os.fsync = timed("fsync", os.fsync)
    render.render_session = timed("session_note", render.render_session)
    render.render_project = timed("state_note", render.render_project)
    render.render_dashboard = timed("dashboard", render.render_dashboard)
    parts = defaultdict(list)
    try:
        for number in range(samples):
            spent.clear()
            start = time.perf_counter()
            memory.save_checkpoint(settings, {"project": "project-0", "agent": "bench", "session_id": "bench",
                                              "completed": [f"step {number}"], "next_action": f"next {number}"})
            total = (time.perf_counter() - start) * 1000
            parts["total"].append(total)
            for name in ("fsync", "session_note", "state_note", "dashboard"):
                parts[name].append(spent[name])
            parts["other"].append(total - sum(spent.values()))
    finally:
        os.fsync, render.render_session, render.render_project, render.render_dashboard = originals
    floor = fsync_floor(base, min(samples, 200))
    shutil.rmtree(base)
    return {"notes": notes, "old_sessions": extra_sessions, "samples": samples, "bare_fsync_ms": floor,
            "ms": {name: quantiles(values) for name, values in parts.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--notes", type=int, nargs="+", default=[100])
    parser.add_argument("--sessions", type=int, nargs="+", default=[0])
    parser.add_argument("--samples", type=int, default=300)
    parser.add_argument("--workdir", default=str(Path.home() / ".cache/leafbaton-profile"))
    parser.add_argument("--out")
    args = parser.parse_args()
    workdir = Path(args.workdir).expanduser()
    workdir.mkdir(parents=True, exist_ok=True)
    results = []
    for notes in args.notes:
        for count in args.sessions:
            results.append(profile(notes, count, args.samples, workdir))
            print(json.dumps(results[-1]), flush=True)
    if args.out:
        Path(args.out).write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    with contextlib.suppress(KeyboardInterrupt):
        main()
