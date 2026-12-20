#!/usr/bin/env python3
"""Build the static site from landing.html and the Markdown docs.

    uv run --with markdown-it-py==4.0.0 python website/build.py --out _site
"""
import argparse
import html
import json
import re
import shutil
from pathlib import Path

from art import dots, logo
from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = "https://jyothiprajith1323.github.io/leafbaton/"
REPO = "https://github.com/jyothiprajith1323/leafbaton/blob/main/"
SUMMARY = "Shared, local-first project memory for AI coding agents. An MCP server over plain Markdown."

PAGES = {p: f"{p.stem}.html" for p in sorted((ROOT / "docs/guide").glob("*.md"))}
PAGES.update({p: f"security-{p.stem}.html" for p in sorted((ROOT / "docs/security").glob("*.md"))})


def page(name, title, body, prefix=""):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><meta name="description" content="{SUMMARY}">
<link rel="canonical" href="{BASE}{'' if name == 'index.html' else name}">
<link rel="icon" href="{prefix}favicon.svg" type="image/svg+xml">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{SUMMARY}">
<meta property="og:type" content="website"><meta property="og:image" content="{BASE}social.png">
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#0a0a0a">
<link rel="stylesheet" href="{prefix}site.css"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header><a class="brand" href="{prefix}index.html">{logo(28)} LEAFBATON</a><a href="{prefix}01-introduction.html">Docs</a>
<a href="{prefix}manual.html">Manual</a><a href="https://github.com/jyothiprajith1323/leafbaton">GitHub</a></header>
<main id="main">{body}</main>
<footer>MIT licensed. No tracking. Not affiliated with Obsidian, Anthropic, OpenAI or Google.</footer>
<script src="{prefix}site.js" defer></script></body></html>
"""


def slug(text):
    return re.sub(r"[^a-z0-9 -]", "", text.lower()).replace(" ", "-")


def render(source, manual=False):
    markdown = MarkdownIt("commonmark").enable("table")
    text = source.read_text(encoding="utf-8")
    # Diagrams render on GitHub; the site links there instead of shipping a diagram library.
    text = re.sub(r"```mermaid.*?```", f"[View this diagram on GitHub]({REPO}{source.relative_to(ROOT).as_posix()})",
                  text, flags=re.S)
    out = markdown.render(text)

    def link(match):
        target, _, anchor = match.group(1).partition("#")
        if re.match(r"[a-z]+:", target) or not target:
            return match.group(0)
        path = (source.parent / target).resolve()
        if path in PAGES:
            url = f"#{anchor or path.stem}" if manual else PAGES[path] + (f"#{anchor}" if anchor else "")
        else:
            url = REPO + path.relative_to(ROOT).as_posix()
        return f'href="{url}"'

    out = re.sub(r'href="([^"]+)"', link, out)
    return re.sub(r"<(h[1-3])>(.*?)</\1>",
                  lambda m: f'<{m[1]} id="{slug(re.sub("<.*?>", "", m[2]))}">{m[2]}</{m[1]}>', out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "_site"))
    out = Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    for asset in (HERE / "assets").iterdir():
        shutil.copy(asset, out / asset.name)
    (out / "favicon.svg").write_text(logo(64, "#0a0a0a"))
    landing = (HERE / "landing.html").read_text().replace("{title}", dots("LEAFBATON"))
    (out / "index.html").write_text(page("index.html", "Leafbaton: shared project memory for coding agents", landing))
    titles = {p: p.read_text().splitlines()[0].lstrip("# ") for p in PAGES}
    search, manual = [], []
    for source, name in PAGES.items():
        nav = "".join(f'<a href="{n}"{" aria-current=page" if n == name else ""}>{titles[p]}</a>' for p, n in PAGES.items())
        box = ('<p><label for="q" class="skip">Search the docs</label><input id="q" type="search" '
               'placeholder="Search the docs"></p><ul id="hits" aria-live="polite"></ul>')
        (out / name).write_text(page(name, f"{titles[source]} · Leafbaton",
                                     f'<nav class="side" aria-label="Documentation">{nav}</nav>{box}{render(source)}'))
        manual.append(f'<section id="{source.stem}">{render(source, manual=True)}</section>')
        for block in re.split(r"(?m)^(?=## )", source.read_text()):
            heading = block.splitlines()[0].lstrip("# ")
            search.append({"title": f"{titles[source]} › {heading}", "url": f"{name}#{slug(heading)}",
                           "text": block.lower()})
    (out / "search.json").write_text(json.dumps(search))
    (out / "manual.html").write_text(page("manual.html", "Leafbaton manual", "".join(manual)))
    (out / "404.html").write_text(page("404.html", "Not found · Leafbaton",
                                       f'<h1>Not found</h1><p><a href="{BASE}">Back to the start</a></p>', BASE))
    urls = ["", "manual.html", *PAGES.values()]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{BASE}{u}</loc></url>" for u in urls) + "</urlset>\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
    print(f"built {len(urls)} pages into {out}")


if __name__ == "__main__":
    main()
