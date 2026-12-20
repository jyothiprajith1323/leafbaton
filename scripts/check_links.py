#!/usr/bin/env python3
"""Fail if a relative link in any Markdown file points nowhere."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
broken = []
for note in ROOT.rglob("*.md"):
    if any(part.startswith(".") and part != ".github" for part in note.relative_to(ROOT).parts):
        continue
    text = re.sub(r"```.*?```", "", note.read_text(encoding="utf-8"), flags=re.S)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        path = target.split("#")[0]
        if path and not re.match(r"[a-z]+:", path) and not (note.parent / path).exists():
            broken.append(f"{note.relative_to(ROOT)}: {target}")
print("\n".join(broken) or "all relative links resolve")
sys.exit(1 if broken else 0)
