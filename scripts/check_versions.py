#!/usr/bin/env python3
"""Every place that states the version must agree; with a tag argument, that too."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
version = re.search(r'__version__ = "([^"]+)"', (ROOT / "src/leafbaton/__init__.py").read_text())[1]
server = json.loads((ROOT / "server.json").read_text())
found = {"server.json": server["version"], **{f"server.json package {i}": p["version"]
                                              for i, p in enumerate(server["packages"])}}
heading = re.search(r"(?m)^## (\S+)", (ROOT / "CHANGELOG.md").read_text())
found["CHANGELOG.md"] = heading[1] if heading else "none"
if len(sys.argv) > 1:
    found["git tag"] = sys.argv[1].removeprefix("v")
marker = f"<!-- mcp-name: {server['name']} -->"
wrong = [f"{name}: {value}" for name, value in found.items() if value != version]
if marker not in (ROOT / "README.md").read_text():
    wrong.append("README.md: no mcp-name marker matching server.json")
print("\n".join(wrong) or f"version {version} is consistent")
sys.exit(1 if wrong else 0)
