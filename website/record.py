#!/usr/bin/env python3
"""Record the (simulated) handoff demo on the site as a short video.

    uv run --with playwright python website/record.py _site OUT.webm [--chromium PATH]
"""
import argparse
import functools
import shutil
import tempfile
import threading
from http.server import ThreadingHTTPServer

from playwright.sync_api import sync_playwright
from shoot import Quiet

parser = argparse.ArgumentParser()
parser.add_argument("site")
parser.add_argument("out")
parser.add_argument("--chromium")
args = parser.parse_args()
server = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=args.site))
threading.Thread(target=server.serve_forever, daemon=True).start()
with sync_playwright() as play, tempfile.TemporaryDirectory() as folder:
    browser = play.chromium.launch(executable_path=args.chromium)
    size = {"width": 960, "height": 600}
    context = browser.new_context(viewport=size, record_video_dir=folder, record_video_size=size)
    page = context.new_page()
    page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
    page.wait_for_timeout(2000)
    page.locator("#demo").scroll_into_view_if_needed()
    for tab in ("#t1", "#t2", "#t3"):
        page.click(tab)
        page.wait_for_timeout(3000)
    video = page.video.path()
    context.close()
    browser.close()
    shutil.copy(video, args.out)
server.shutdown()
