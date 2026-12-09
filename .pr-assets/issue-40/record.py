"""Record issue 40's evidence: `learn lesson` and `learn review` run as the terminal runs
them, on a scratch database, with a fake `copilot` CLI on PATH as the model, and each page
they open driven in Chromium to the end, with screenshots.

Run from the repo root: uv run --locked python .pr-assets/issue-40/record.py SCRATCH_DIR
"""

import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

# The fake model: tests/conftest.py's FakeLLM, run as the `copilot` binary (the pattern of
# tests/test_llm.py's fake copilot). No source search: the lesson is built from --context.
FAKE_COPILOT = """#!{python}
import json, sys
sys.path.insert(0, {tests!r})
from conftest import FakeLLM
prompt = sys.stdin.read().replace("\\u2060", "")
print(json.dumps(FakeLLM(urls=()).reply(prompt, False)))
"""
BROWSER = """#!{python}
import sys
from pathlib import Path
Path({log!r}).write_text(sys.argv[1])
"""
STATE = (REPO / "tests/test_lesson_page.py").read_text().split('STATE = """')[1].split('"""')[0]


def closed_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def learn(scratch, env, *argv):
    """`learn ARGV`, except that it never looks for a `learn serve` on this machine: one may
    be running on the real database."""
    code = (f"from learn import cli; cli.SERVE_PORT = {closed_port()};"
            f" cli.main({list(argv)!r})")
    log = (scratch / f"{argv[0]}.log").open("w")
    return subprocess.Popen([sys.executable, "-c", code], env=env, stdout=log,
                            stderr=subprocess.STDOUT, cwd=scratch)


def wait_url(path, proc):
    for _ in range(600):
        if path.exists():
            url = path.read_text()
            path.unlink()
            return url
        if proc.poll() is not None:
            raise SystemExit(f"learn exited early: {proc.returncode}")
        time.sleep(0.2)
    raise SystemExit("no page opened")


def open_card(db):
    with sqlite3.connect(db) as c:
        return c.execute("SELECT s.retry, s.kind, c.kind, c.answer FROM steps s LEFT JOIN cards"
                         " c ON c.id = s.card_id WHERE s.served_at IS NOT NULL"
                         " ORDER BY s.served_at DESC, s.id DESC").fetchone()


def drive(page, db, on_card, shots):
    while (state := page.wait_for_function(STATE, timeout=30_000).json_value()) != "done":
        retry, step_kind, kind, answer = open_card(db)
        if on_card(page, state, retry, step_kind, kind):
            continue
        if state == "free":
            page.fill("#answer", answer if kind == "exact" else "the right idea")
            page.click("#submit")
        elif state == "pick":
            options = page.locator(".opts button")
            (options.filter(has_text=answer) if kind == "mc" else options).first.click()
        else:
            page.click("#next")
    shots("done")


def run(scratch, env, argv, size, on_card_for):
    url_file = scratch / "url"
    proc = learn(scratch, env, *argv)
    url = wait_url(url_file, proc)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": size[0], "height": size[1]},
                                device_scale_factor=1)
        page.on("pageerror", lambda e: errors.append(str(e)))

        def shots(name):
            page.screenshot(path=OUT / f"{argv[0]}-{name}.png", full_page=True)
            print("  screenshot", f"{argv[0]}-{name}.png")

        page.goto(url)
        drive(page, scratch / "learn.db", on_card_for(shots), shots)
        browser.close()
    proc.wait(30)
    try:
        urllib.request.urlopen(url.split("?")[0], timeout=2)
        gone = False
    except urllib.error.URLError:
        gone = True
    print(f"  {' '.join(argv[:2])}: exit {proc.returncode}, page errors {errors},"
          f" server gone after the session: {gone}")
    print("  terminal:", (scratch / f"{argv[0]}.log").read_text().strip().replace("\n", " | "))
    return proc.returncode == 0 and not errors and gone


def lesson_cards(shots):
    seen = set()

    def on_card(page, state, retry, step_kind, kind):
        if step_kind == "explain" and "explain" not in seen:
            seen.add("explain")
            shots("1-explain-card")
            page.click("#dgt")
            page.wait_for_selector("#help .told >> nth=2")
            page.click("#help .told >> nth=0 >> text=This helped")
            page.click("#help .told >> nth=0 >> text=Closer, but still lost")
            page.wait_for_selector("#help .told >> nth=3")
            page.fill("#askq", "Why does the lookup happen late?")
            page.click("#ask")
            page.wait_for_selector("#help .told >> nth=4")
            shots("2-dont-get-this-explain")
            return False
        if state != "free" or kind != "free" or retry:
            return False
        if "wrong" not in seen:
            seen.add("wrong")
            page.click("#dgt")
            shots("3-why-reasons")
            page.click("text=The question is unclear")
            page.wait_for_selector("#help .told >> text=Asked another way")
            page.fill("#answer", "no idea, something about imports")
            shots("4-free-text-typed")
            page.click("#submit")
            page.wait_for_selector("text=Graded again.")
            shots("5-free-text-graded-again")
            page.click("#next")
            return True
        if "unknown" not in seen:
            seen.add("unknown")
            page.click("#dgt")
            page.click("text=I don't know the answer")
            page.wait_for_selector("text=Graded again.")
            page.click("#dgt")
            page.click("text=This is obvious to me")
            page.click("#help .told >> text=Show answer")
            page.click("#help .told >> text=Add to reviews")
            page.wait_for_selector("text=In your reviews")
            shots("6-dont-know-then-contrast-added")
            page.click("#next")
            return True
        if "right" not in seen:
            seen.add("right")
            page.fill("#answer", "the right idea: calls look the name up when they run")
            page.click("#submit")
            page.wait_for_selector("text=Graded good.")
            shots("7-free-text-graded-good")
            page.click("#next")
            return True
        return False

    return on_card


def review_cards(shots):
    asked = []

    def on_card(page, state, retry, step_kind, kind):
        if state != "free":
            return False
        asked.append(1)
        if len(asked) == 1:
            page.fill("#answer", "the right answer: every caller looks it up on the module")
            page.click("#submit")
            page.wait_for_selector("text=Graded good.")
            page.click(".grades >> text=Easy")
            shots("1-graded-good-changed-to-easy")
        elif len(asked) == 2:
            page.click("#dgt")
            shots("2-why-reasons")
            page.click("text=I don't know the answer")
            page.wait_for_selector("text=Graded again.")
            page.wait_for_selector("#help .told")
            shots("3-dont-know")
        else:
            return False
        page.click("#next")
        return True

    return on_card


def main(scratch):
    scratch = Path(scratch).resolve()
    scratch.mkdir(parents=True)
    bin_dir = scratch / "bin"
    bin_dir.mkdir()
    for name, text in (("copilot", FAKE_COPILOT.format(python=sys.executable,
                                                       tests=str(REPO / "tests"))),
                       ("open-url", BROWSER.format(python=sys.executable,
                                                   log=str(scratch / "url")))):
        (bin_dir / name).write_text(text)
        (bin_dir / name).chmod(0o755)
    sys.path.insert(0, str(REPO / "tests"))
    from conftest import DOCS, PAGES  # the fake model's lesson quotes this page
    (scratch / "context.txt").write_text(PAGES[DOCS])
    env = dict(os.environ, LEARN_DB=str(scratch / "learn.db"), LEARN_LLM="copilot",
               PATH=f"{bin_dir}:{os.environ['PATH']}", BROWSER=f"{bin_dir}/open-url %s")
    ok = run(scratch, env, ["lesson", "monkey patching", "--context", "context.txt"],
             (1280, 900), lesson_cards)
    # Two cards due for review, as a lesson leaves them three days on.
    seed = ("from datetime import timedelta; from fsrs import Rating; from learn import store\n"
            "c = store.connect()\n"
            "for q in ('Why does patching math.sqrt reach every caller that goes through math?',"
            " 'What does a def statement bind?'):\n"
            "    cid = store.add_card(c, q, 'Callers look sqrt up on the shared module object.',"
            " 'evidence', idea_units=['looked up on the module'])\n"
            "    store.record_review(c, cid, Rating.Good, '', at=store.now() - timedelta(days=3),"
            " origin='lesson')\n")
    subprocess.run([sys.executable, "-c", seed], env=env, check=True, cwd=scratch)
    ok &= run(scratch, env, ["review"], (390, 844), review_cards)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main(sys.argv[1])
