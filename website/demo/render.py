#!/usr/bin/env python3
"""Turn transcript.json into the demo video, README preview, poster, social card and screenshots.

    uv run --with playwright --with imageio-ffmpeg python website/demo/render.py [--chromium PATH]

Frames are drawn one by one (not screen-recorded), so the result is the same on a slow machine.
"""
import argparse
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEBSITE, ROOT = HERE.parent, HERE.parent.parent
sys.path.insert(0, str(WEBSITE))

import imageio_ffmpeg  # noqa: E402
from art import dots, logo  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

LABEL = "Real Claude Code and Codex CLI · model replies are scripted · synthetic project"
CSS = """html,body{margin:0;width:1280px;height:720px;overflow:hidden;background:#0a0a0a;color:#f5f5f5;
font:22px/1.5 "JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;
background-image:radial-gradient(#222 1.5px,transparent 1.5px);background-size:26px 26px}
.wrap{padding:44px 64px}h1{font-size:30px;margin:0 0 6px;text-transform:uppercase;letter-spacing:.06em}
h1::before{content:"● ";color:#ff3b30;font-size:.7em}.sub{color:#a8a8a8;margin:0 0 22px;font-size:20px}
pre{margin:0;background:#121212;border:1px solid #2a2a2a;border-radius:16px;padding:24px 28px;font:inherit;
white-space:pre-wrap;height:470px;overflow:hidden;box-sizing:border-box}b{color:#ff3b30;font-weight:400}
.label{position:fixed;left:64px;bottom:22px;font-size:16px;color:#a8a8a8}
.centre{padding:120px 90px}.tag{font-size:38px;line-height:1.4;margin-top:44px}"""


def document(body):
    return f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}<div class=label>{LABEL}</div>"


def panel(title, sub, lines):
    return document(f'<div class=wrap><h1>{title}</h1><p class=sub>{sub}</p><pre>{chr(10).join(lines)}</pre></div>')


def saved(data):
    out = ["<b>save_checkpoint</b>"]
    for key, value in data.items():
        out += [f"  {key}"] + [f"    {html.escape(v)}" for v in (value if isinstance(value, list) else [value])]
    return out


def received(context, highlight):
    keep = [line for line in context.splitlines()[2:] if not line.startswith(("Repository", "Last checkpoint"))]
    return [f"<b>{html.escape(x)}</b>" if x.startswith(highlight) else html.escape(x) for x in keep][:14]


def scenes(t):
    """(title, subtitle, lines, seconds) — lines appear progressively within the seconds."""
    note = t["state_note"].split("## Objective", 1)[1]
    vault = ["## Objective"] + [x for x in note.splitlines() if x and "none recorded" not in x]
    vault = [f"<b>{html.escape(x)}</b>" if x.startswith("##") else html.escape(x) for x in vault
             if x not in ("## Files affected", "## Verification", "## Current phase", "not recorded")]
    return [
        ("1 · Claude Code starts a project", "It records a checkpoint through the MCP tool",
         saved(t["claude_saved"]), 9),
        ("2 · Codex opens the same project", "This was in its first request to the model, before any tool call",
         received(t["codex_received"], "Next action"), 9),
        ("3 · Codex finishes the next phase", "and records where it stopped", saved(t["codex_saved"]), 6),
        ("4 · Another client picks it up", "The official MCP SDK client (not a coding agent) calls get_context",
         received(t["sdk_received"], "Next action"), 8),
        ("5 · You review the vault", "Projects/redorbit/State.md: plain Markdown on your disk", vault[2:13], 8),
    ]


TITLE = document(f'<div class=centre>{logo(90)}<div style="width:760px;margin-top:36px">{dots("LEAFBATON")}</div>'
                 '<div class=tag>Your agents change.<br>Your project memory stays.</div></div>'
                 ).replace('class="dots"', 'width="760"')
END = document('<div class=centre><div class=tag>Shared, local-first project memory<br>for AI coding agents.</div>'
               '<p class=sub style="margin-top:40px">github.com/jyothiprajith1323/leafbaton · MIT · early alpha</p></div>')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium")
    args = parser.parse_args()
    transcript = json.loads((HERE / "transcript.json").read_text(encoding="utf-8"))
    media, assets = ROOT / "docs/media", WEBSITE / "assets"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as play:
        folder = Path(folder)
        browser = play.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        frames = []

        def shot(markup, seconds, keep=None):
            page.set_content(markup)
            path = folder / f"{len(frames):03d}.png"
            page.screenshot(path=path)
            frames.append((path, seconds))
            if keep:
                page.screenshot(path=keep)

        shot(TITLE, 4, assets / "demo-poster.png")
        for number, (title, sub, lines, seconds) in enumerate(scenes(transcript), 1):
            steps = min(len(lines), 8)
            for step in range(1, steps):
                shot(panel(title, sub, lines[:len(lines) * step // steps]), 0.28)
            shot(panel(title, sub, lines), seconds - 0.28 * (steps - 1),
                 media / f"screenshot-{number}.png" if number in (2, 5) else None)
        shot(END, 4)
        card = browser.new_page(viewport={"width": 1280, "height": 640})
        card.set_content(TITLE.replace("height:720px", "height:640px").replace(f"<div class=label>{LABEL}</div>", "")
                         .replace("padding:120px 90px", "padding:90px 90px"))
        card.screenshot(path=assets / "social.png")
        browser.close()
        listing = folder / "frames.txt"
        listing.write_text("".join(f"file '{p}'\nduration {s:.2f}\n" for p, s in frames) + f"file '{frames[-1][0]}'\n")
        source = [ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing)]
        subprocess.run([*source, "-vf", "fps=24,format=yuv420p", "-c:v", "libx264", "-crf", "24", "-preset", "medium",
                        "-movflags", "+faststart", str(assets / "demo.mp4")], check=True)
        subprocess.run([*source, "-vf", "fps=4,scale=640:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=32[p];"
                        "[b][p]paletteuse=dither=none", "-loop", "0", str(media / "demo-preview.gif")], check=True)
    print(f"{sum(s for _, s in frames):.0f} s, {len(frames)} frames")
    for path in (assets / "demo.mp4", media / "demo-preview.gif", assets / "social.png"):
        print(path.relative_to(ROOT), f"{path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
