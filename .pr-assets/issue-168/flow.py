#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright==1.65.3"]
# ///
"""flow.py REPO SHOTS: run REPO's `learn serve` on made-up progress and drive the course page."""

import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

repo, shots = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
shots.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:8797"
COURSE = "https://demo.kennedymindeman.dev/p/chart-rules-quiz/index.html"


def save(results, done, finished=None):
    days = [
        (dt.datetime.now().astimezone().date() - dt.timedelta(days=n)).isoformat()
        for n in (0, 1)
    ]
    progress = {
        "lesson": 2,
        "step": 1,
        "lessonsDone": done,
        "finishedAt": finished,
        "days": days,
    }
    state = {
        "values": {"course-progress": progress},
        "versions": {"course-progress": 1},
    }
    (results / "chart-rules-quiz.json").write_text(json.dumps(state))


def get(path):
    with urllib.request.urlopen(URL + path, timeout=5) as r:
        return json.load(r)


with tempfile.TemporaryDirectory() as tmp:
    results = Path(tmp) / "results"
    results.mkdir()
    env = os.environ | {
        "LEARN_DB": f"{tmp}/learn.db",
        "LEARN_RESULTS_DIR": str(results),
    }
    learn = str(repo / ".venv/bin/learn")
    server = subprocess.Popen([learn, "serve", "--port", "8797"], env=env, cwd=tmp)
    try:
        for _ in range(60):
            try:
                get("/version")
                break
            except OSError:
                time.sleep(0.5)
        print("not started:", get("/course"))
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for name, width, height in (
                ("phone", 390, 844),
                ("narrow", 320, 640),
                ("desktop", 1280, 800),
            ):
                for scheme in ("dark", "light"):
                    page = browser.new_page(
                        viewport={"width": width, "height": height},
                        device_scale_factor=2,
                        color_scheme=scheme,
                    )
                    errors = []
                    page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                    page.route(
                        COURSE,
                        lambda r: r.fulfill(
                            body="<p>The course</p>", content_type="text/html"
                        ),
                    )
                    save(results, [1])
                    page.goto(URL + "/course/page")
                    expect(page.get_by_text("1 of 3 lessons finished")).to_be_visible()
                    expect(page.get_by_text("2-day streak.")).to_be_visible()
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    )
                    assert (
                        page.get_by_role("link", name="Continue").bounding_box()[
                            "height"
                        ]
                        >= 44
                    )
                    page.screenshot(path=shots / f"{name}-{scheme}.png")
                    page.get_by_role("link", name="Continue").click()
                    expect(page.get_by_text("The course")).to_be_visible()
                    assert page.url == COURSE
                    save(results, [1, 2, 3], "2026-12-31T18:00:00.000Z")
                    page.go_back()
                    expect(
                        page.get_by_role("heading", name="No course right now")
                    ).to_be_visible()
                    expect(page.get_by_role("listitem")).to_have_text(["Chart design"])
                    page.screenshot(path=shots / f"{name}-{scheme}-finished.png")
                    assert not errors, errors
                    page.close()
            browser.close()
        print("finished:", get("/course"))
        until = dt.datetime.now().astimezone().date().isoformat()
        for args in ([until], ["--off"]):
            subprocess.run([learn, "pause-cards", *args], env=env, check=True)
            print("cards_paused_until:", get("/today")["cards_paused_until"])
        print("flow ok")
    finally:
        server.terminate()
        server.wait(10)
