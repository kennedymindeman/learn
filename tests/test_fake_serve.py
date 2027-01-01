"""The UI tests' synthetic server, ios/UITests/fake_serve.py, run as they run it: a subprocess
on a scratch database."""

import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SERVE = Path(__file__).resolve().parents[1] / "ios/UITests/fake_serve.py"


def free_port():
    """A free port N whose N+1 is free too: --seed serves a second database there."""
    while True:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port + 1))
            except OSError:
                continue
        return port


@pytest.fixture
def serve(tmp_path):
    """Start fake_serve on `tmp_path`'s database; every server is stopped afterwards."""
    procs = []

    def start(*args, now=None):
        port = free_port()
        env = dict(
            os.environ, LEARN_DB=str(tmp_path / "learn.db"), TZ="America/Chicago"
        )
        if now:
            env["FAKE_NOW"] = now
        p = subprocess.Popen(
            [sys.executable, str(SERVE), str(port), *args],
            env=env,
            cwd=SERVE.parent,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        procs.append(p)
        for _ in range(150):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/progress", timeout=1)
                return port
            except (urllib.error.URLError, ConnectionError):
                if p.poll() is not None:
                    raise RuntimeError(p.stdout.read().decode()) from None
                time.sleep(0.2)
        raise RuntimeError("fake_serve never answered")

    yield start
    for p in procs:
        p.kill()
        p.wait()


def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as r:
        return json.loads(r.read())


def add_review_cards(port):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/test/review-cards",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def polish_prompts(db):
    with sqlite3.connect(db) as c:
        return [
            r[0][:15]
            for r in c.execute(
                "SELECT prompt FROM cards WHERE prompt LIKE 'Polish card%' ORDER BY id"
            )
        ]


# 03:20 on 2026-11-08 is the hour that broke it: a week after DST ended, "N days ago" from
# 03:20 CST is 04:20 CDT before the change, past the 04:00 day boundary.
@pytest.mark.parametrize(
    "now",
    [
        "2026-11-08T03:20:00-06:00",
        "2026-11-08T03:59:00-06:00",
        "2026-11-08T00:30:00-06:00",
        "2026-11-08T13:00:00-06:00",
        "2026-03-10T03:30:00-05:00",
        "2026-07-01T23:30:00-05:00",
    ],
)
def test_seeded_streak_is_six_days_one_freeze_at_any_hour(serve, now):
    port = serve("--seed", now=now)
    assert get(port, "/today") == {
        "reviewed_today": False,
        "streak": 6,
        "freezes": 1,
        "cards_paused_until": None,
    }


def test_review_cards_adds_two_due_cards_per_call(serve, tmp_path):
    port = serve()
    assert add_review_cards(port) == (200, {"batch": 1})
    assert add_review_cards(port) == (200, {"batch": 2})
    assert polish_prompts(tmp_path / "learn.db") == [
        "Polish card 1.1",
        "Polish card 1.2",
        "Polish card 2.1",
        "Polish card 2.2",
    ]
    assert get(port, "/progress")["review_minutes"] > 0


def test_review_cards_after_a_restart_on_the_same_database(serve, tmp_path):
    assert add_review_cards(serve()) == (200, {"batch": 1})
    assert add_review_cards(serve()) == (200, {"batch": 2})
    assert len(polish_prompts(tmp_path / "learn.db")) == 4


def test_review_cards_called_at_once(serve, tmp_path):
    port = serve()
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(lambda _: add_review_cards(port), range(8)))
    assert sorted(body["batch"] for _, body in results) == list(range(1, 9))
    assert len(polish_prompts(tmp_path / "learn.db")) == 16


def post(port, path, body=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=json.dumps(body or {}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def answer(port, sid, step, text):
    """Answer and wait for the grade; one the synthetic grader gives up on is graded Good."""
    aid = post(
        port, f"/sessions/{sid}/attempts", {"step_id": step["step_id"], "answer": text}
    )["attempt_id"]
    while (fb := get(port, f"/attempts/{aid}"))["grade_status"] == "pending":
        time.sleep(0.1)
    if fb["needs_grade"]:
        post(port, f"/attempts/{aid}/grade", {"grade": "good"})
    return fb


def test_the_reason_picker_flow_runs_on_the_real_server(serve, monkeypatch):
    """PolishTests' reason picker flow over HTTP: an answered card reworded, the next card's
    contrast card added once answered, and a book card served with its book's title."""
    monkeypatch.setenv("REEXPLAIN_DELAY", "0")
    monkeypatch.setenv("GRADE_DELAY", "0")
    port = serve("--seed")
    assert post(port, "/test/reason-cards") == {"batch": 1}
    sid = post(port, "/sessions")["session_id"]
    seen = {}
    while (
        len(seen) < 3
    ):  # wrong answers come back as retries: stop once all three are seen
        step = post(port, f"/sessions/{sid}/next")
        prompt, path = step["prompt"], f"/steps/{step['step_id']}/confusing"
        if prompt.startswith("Reason card 1.1"):
            right = answer(port, sid, step, "billing.now, the name billing looks up")
            seen["unclear"] = post(port, path, {"reason": "unclear"})["sections"]
            continue
        if prompt.startswith("Reason card 1.2"):  # "obvious" is offered once answered
            answer(port, sid, step, "clock's attribute now, and no other name")
            out = post(port, path, {"reason": "obvious"})
            seen["obvious"] = out["sections"]
            post(port, f"/confusions/{out['confusion_id']}/card", {"index": 0})
            continue
        if prompt.startswith("Reason book card"):
            seen["book"] = step["book"]
            wrong = answer(port, sid, step, "x")
            continue
        answer(port, sid, step, "x")
    assert seen["unclear"][0]["text"] == (
        "Put plainly: After `from clock import now` in"
        " billing, which name should the test patch?"
    )
    assert seen["obvious"][0]["kind"] == "contrast"
    assert seen["book"] == "Pride and Prejudice"
    # Free recall graded by fake_serve's grader gets a proposal, not a grade to give.
    assert (right["proposed"], right["needs_grade"]) == ("good", False)
    assert (wrong["proposed"], wrong["needs_grade"]) == ("again", False)
    log = post(port, "/test/reasons")
    assert log["modes"] == ["unclear", "obvious"]
    assert [p[:15] for p in log["unclear"]] == ["Reason card 1.1"]
    assert log["added"] == [seen["obvious"][0]["text"]]


def test_an_idle_sessions_card_comes_back_as_another_step(serve, tmp_path):
    """What the app relies on to send a refused answer again (#171): the refusal is a 409 that
    names no attempt, the same card comes back as a new step, and one answer is recorded."""
    port = serve()
    add_review_cards(port)
    sid = post(port, "/sessions")["session_id"]
    old = post(port, f"/sessions/{sid}/next", {"leaving": None})
    assert post(port, "/test/idle-sessions") == {"idle": 1}
    with pytest.raises(urllib.error.HTTPError) as refused:
        answer(port, sid, old, "x")
    assert refused.value.code == 409
    assert json.loads(refused.value.read()) == {
        "error": "no open question with that id in this session"
    }
    new = post(port, f"/sessions/{sid}/next", {"leaving": old["step_id"]})
    assert new["step_id"] != old["step_id"]
    assert [new[k] for k in ("card_id", "prompt", "type")] == [
        old[k] for k in ("card_id", "prompt", "type")
    ]
    answer(port, sid, new, "x")
    with sqlite3.connect(tmp_path / "learn.db") as c:
        assert c.execute("SELECT step_id, answer FROM attempts").fetchall() == [
            (new["step_id"], "x")
        ]


def test_the_course_is_a_stand_in(serve):
    """WebCourseTests' course: never a real one, and its progress is beside the scratch database."""
    port = serve()

    def page(path):
        url = f"http://127.0.0.1:{port}{path}"
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.read()

    assert get(port, "/course") == {"course": None}
    post(port, "/test/course")
    active = {"title": "Chart design", "lessons_total": 3, "path": "/course/page"}
    assert get(port, "/course") == {"course": {**active, "lessons_done": 0}}
    lesson = f"http://127.0.0.1:{port}/test/lesson"
    assert lesson.encode() in page("/course/page")
    assert b"Stand-in lesson" in page("/test/lesson")
    assert b"An embedded link elsewhere" in page("/test/embedded")
    with pytest.raises(urllib.error.HTTPError, match="503"):
        page("/test/flaky")
    assert b"It loaded this time" in page("/test/flaky")
    post(port, "/test/lesson-done")
    assert get(port, "/course") == {"course": {**active, "lessons_done": 1}}
    post(port, "/test/course")  # starts over
    assert get(port, "/course") == {"course": {**active, "lessons_done": 0}}
