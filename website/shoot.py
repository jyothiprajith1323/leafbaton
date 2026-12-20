#!/usr/bin/env python3
"""Screenshots, the social card and the PDF manual from a built site.

    uv run --with playwright python website/shoot.py _site OUTDIR [--chromium PATH]
"""
import argparse
import functools
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from art import dots, logo
from playwright.sync_api import sync_playwright

CARD = """<body style="margin:0;width:1200px;height:630px;background:#0a0a0a;color:#f5f5f5;font-family:monospace;
background-image:radial-gradient(#222 1.5px,transparent 1.5px);background-size:26px 26px">
<div style="padding:80px">{logo}<div style="margin:48px 0;width:900px">{title}</div>
<div style="font-size:42px;line-height:1.4">Your agents change.<br>Your project memory stays.</div></div></body>"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("site")
    parser.add_argument("out")
    parser.add_argument("--chromium")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=args.site))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    with sync_playwright() as play:
        browser = play.chromium.launch(executable_path=args.chromium)
        problems = []
        for name, width in (("desktop", 1200), ("mobile", 375)):
            tab = browser.new_page(viewport={"width": width, "height": 800})
            tab.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
            tab.goto(url + "/index.html")
            tab.click("#t3")
            assert tab.is_visible("#p3") and tab.is_hidden("#p1"), "demo tabs do not switch"
            tab.screenshot(path=out / f"{name}.png", full_page=True)
            overflow = tab.evaluate("document.documentElement.scrollWidth - innerWidth")
            print(f"{name}: horizontal overflow {overflow}px")
        tab.goto(url + "/01-introduction.html")
        tab.fill("#q", "handoff")
        tab.wait_for_selector("#hits a")
        print("search hits:", tab.locator("#hits a").count())
        tab.set_viewport_size({"width": 1200, "height": 630})
        tab.set_content(CARD.format(logo=logo(110), title=dots("LEAFBATON")).replace('class="dots"', 'width="900"'))
        tab.screenshot(path=out / "social.png")
        tab.goto(url + "/manual.html")
        tab.pdf(path=out / "leafbaton-manual.pdf", format="A4", print_background=True,
                margin={"top": "16mm", "bottom": "16mm", "left": "14mm", "right": "14mm"})
        browser.close()
    server.shutdown()
    print("console errors:", problems or "none")


if __name__ == "__main__":
    main()
