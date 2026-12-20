"""The optional fast grader through the same submit and feedback calls as both clients."""

import http.client
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fsrs import Rating

from learn import jev, lessons, session, store

pytestmark = pytest.mark.skipif(os.name != "posix", reason="trial runs on the mini")
IDEAS = ["The interface stays the same", "The implementation changes"]


def reply(choice="sufficient", first=1, second=1):
    scores = dict(
        contradiction=int(choice == "wrong"),
        alternate=int(choice != "wrong"),
        review=0,
        u0=first,
        u1=second,
        hint0=first,
        hint1=second,
    )
    answers = {key: {"type": "noul", "noul": value} for key, value in scores.items()}
    probs = dict(sufficient=0, partial=0, wrong=0, uncertain=0)
    probs[choice] = 1
    answers["verdict"] = {"type": "choice", "choice": choice, "probabilities": probs}
    return {"model": "jev-1.16.0", "answers": answers, "usage": {"input_tokens": 720}}


@pytest.fixture
def trial(tmp_path, monkeypatch):
    marker = tmp_path / ".config/learn/jev-trial"
    marker.parent.mkdir(parents=True)
    marker.write_text(f"{int(time.time())}\n")
    key = tmp_path / ".config/typesafe/api-key"
    key.parent.mkdir()
    key.write_text("fake")

    class Provider:
        status = 200
        result = reply()
        requests = []
        marker_path = marker

        def connect(self):
            pass

        def request(self, method, path, body, headers):
            self.requests.append(
                (method, path, json.loads(body), headers["Authorization"])
            )

        def getresponse(self):
            return self

        def read(self, *args):
            return json.dumps(self.result).encode()

        def close(self):
            pass

    provider = Provider()
    monkeypatch.setattr(http.client, "HTTPSConnection", lambda host, timeout: provider)
    return provider


def submit(conn, answer, ideas=IDEAS, source="private source", item_id=None):
    cid = store.add_card(
        conn,
        "What changes?",
        "Same interface, different implementation.",
        source,
        idea_units=ideas,
        explanation="private explanation",
        item_id=item_id,
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    return session.submit(conn, sid, step["step_id"], answer)["attempt_id"]


def test_clean_pass_has_no_generated_note(conn, fake, trial):
    aid = submit(conn, "New implementation, same interface.")
    fb = session.poll_feedback(conn, aid)
    assert (fb["final"], fb["note"], fake.prompts) == ("good", "", [])
    ((method, path, body, auth),) = trial.requests
    assert (method, path, auth) == ("POST", "/v1/systemone", "Bearer fake")
    assert body["state"] == {
        "question": "What changes?",
        "reference": fb["reference"],
        "required": IDEAS,
        "student_answer": fb["answer"],
    }
    assert "private" not in json.dumps(body)
    assert session.set_grade(conn, aid, "hard")["final"] == "hard"


@pytest.mark.parametrize(
    "choice, answer, rating, note",
    [
        (
            "wrong",
            "Only the interface changes.",
            "again",
            "Correction: " + "; ".join(IDEAS),
        ),
        (
            "partial",
            "The interface stays the same.",
            "hard",
            f"Right: {IDEAS[0]}. Missing: {IDEAS[1]}",
        ),
    ],
)
def test_correction_on_the_first_open_poll(
    conn, fake, trial, monkeypatch, choice, answer, rating, note
):
    trial.result = reply(choice, int(choice == "partial"), 0)
    release = threading.Event()
    trial.getresponse = lambda: release.wait(2) and trial
    aid = submit(conn, answer)
    original = session._attempt

    def after_read(conn, aid):
        row = original(conn, aid)
        if threading.current_thread() is threading.main_thread():
            release.set()
        return row

    monkeypatch.setattr(session, "_attempt", after_read)
    fb = session.poll_feedback(conn, aid)
    assert (fb["final"], fb["note"], fake.prompts) == (rating, note, [])


@pytest.mark.parametrize(
    "problem",
    [
        "alternate",
        "hint",
        "malformed",
        "contradiction",
        "model",
        "low",
        "inconsistent",
        "mixed",
        "review",
        "error",
        "no evidence",
        "possible hint",
        "duplicate",
        "oversize",
    ],
)
def test_defer_to_grader_with_follow_up(conn, fake, trial, problem):
    if problem == "no evidence":
        trial.result["answers"]["hint0"]["noul"] = 0
    elif problem == "possible hint":
        trial.result = reply("wrong", 0, 0)
        trial.result["answers"]["hint0"]["noul"] = 1
    elif problem in ("duplicate", "oversize"):
        raw = trial.read()
        bad = (
            raw.replace(b'"review":', b'"review":{"noul":1},"review":')
            if problem == "duplicate"
            else raw.ljust(65536) + b"{}"
        )
        trial.read = lambda size: bad[:size]
    elif problem == "alternate":
        trial.result = reply("wrong", 0, 0)
        trial.result["answers"]["alternate"]["noul"] = 0.8
    elif problem == "hint":
        trial.result = reply("partial", 0, 1)
        trial.result["answers"]["hint0"]["noul"] = 0.7
    elif problem == "malformed":
        trial.result["answers"]["u0"]["noul"] = True
    elif problem == "model":
        trial.result["model"] = "other"
    elif problem == "low":
        trial.result["answers"]["verdict"]["probabilities"].update(
            sufficient=0.7, partial=0.3
        )
    elif problem == "inconsistent":
        trial.result["answers"]["verdict"]["probabilities"]["wrong"] = 1
    elif problem == "mixed":
        trial.result = reply("sufficient", 1, 0)
    elif problem == "error":
        trial.status = 503
    else:
        trial.result["answers"][problem]["noul"] = 0.9
    fb = session.poll_feedback(conn, submit(conn, "close"))
    assert len(trial.requests) == len(fake.prompts) == 1
    assert fb["final"] == "hard" and fb["probe"]["status"] == "open"


@pytest.mark.parametrize(
    "source", ["lesson 1: split", "A book", "linked", "duplicate ideas"]
)
def test_ineligible_scheduled_reviews(conn, fake, trial, source):
    conn.execute(
        "INSERT INTO books VALUES (1,'book','A book','author','','straight','[]','')"
    )
    conn.execute("INSERT INTO lessons VALUES (1,'topic','','','ready',NULL)")
    conn.execute("INSERT INTO items VALUES (1,1,1,'item','conceptual','done',NULL)")
    ideas = ["A unit.", "a UNIT"] if source == "duplicate ideas" else IDEAS
    aid = submit(conn, "right", ideas, source, 1 if source == "linked" else None)
    assert session.poll_feedback(conn, aid)["final"] == "good"
    assert not trial.requests


@pytest.mark.parametrize("slow", ["connect", "getresponse"])
def test_late_provider_cannot_replace_grade_or_override(
    conn, fake, trial, monkeypatch, slow
):
    entered, release, closed = threading.Event(), threading.Event(), threading.Event()

    def block():
        entered.set()
        release.wait(3)
        return trial

    monkeypatch.setattr(jev, "WAIT_SECONDS", 0.15)
    setattr(trial, slow, block)
    trial.close = closed.set
    aid = submit(conn, "late")
    try:
        assert entered.wait(1)
        fb = session.poll_feedback(conn, aid)
        assert fb["proposed"] == "again" and not closed.is_set()
        session.set_grade(conn, aid, "easy")
    finally:
        release.set()
    assert closed.wait(1)
    assert len(trial.requests) == int(slow == "getresponse")
    fb = session.feedback(conn, aid)
    assert (fb["proposed"], fb["final"]) == ("again", "easy")


def test_last_request_is_reserved_once_even_on_failure(trial):
    trial.marker_path.write_text(f"{int(time.time())}\n" + "x" * 349)
    trial.status = 500
    card = {"prompt": "Q", "answer": "A", "idea_units": json.dumps(IDEAS)}
    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(lambda i: jev.grade(card, "A"), range(4))) == [None] * 4
    assert jev.grade(card, "A") is None and len(trial.requests) == 1
    assert trial.marker_path.read_text().splitlines()[1] == "x" * 350


@pytest.mark.parametrize("excluded", ["expired", "future", "off", "no units", "lesson"])
def test_exclusions_send_nothing(conn, fake, trial, excluded):
    if excluded == "expired":
        trial.marker_path.write_text(f"{int(time.time()) - 604800}\n")
    elif excluded == "future":
        trial.marker_path.write_text(f"{int(time.time()) + 100}\n")
    elif excluded == "off":
        trial.marker_path.unlink()
    if excluded == "lesson":
        lessons.create(conn, "t")
        sid = session.start(conn)
        while (step := session.next_step(conn, sid))["kind"] != "question":
            pass
        aid = session.submit(conn, sid, step["step_id"], "right")["attempt_id"]
    else:
        aid = submit(conn, "right", ideas=[] if excluded == "no units" else IDEAS)
    assert session.poll_feedback(conn, aid)["final"] == "good"
    assert not trial.requests
