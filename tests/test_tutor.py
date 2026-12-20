"""Tutor questions use the visible result and leave the scheduled review alone."""

from datetime import timedelta

import pytest
import test_api
from fsrs import Rating

from learn import session, store

http = test_api.call


def review(conn, answer):
    cid = store.add_card(conn, "Name both.", "X and Y.", "s", idea_units=["X", "Y"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = session.start(conn)
    step = session.next_step(conn, sid)["step_id"]
    aid = session.submit(conn, sid, step, answer)["attempt_id"]
    session.drain()
    return sid, aid, f"/steps/{step}/confusing"


@pytest.mark.parametrize(
    "answer, reading, verdict",
    [
        ("close, Y only", None, "failed"),
        ("right, X and Y", None, "passed"),
        ("another way", "The wording allows either order.", "passed"),
    ],
)
def test_tutor_distinguishes_hard_answers(http, conn, fake, answer, reading, verdict):
    fake.stage2 = "hard"
    fake.probe = None
    fake.other_reading = reading
    _, aid, path = review(conn, answer)
    before = session.feedback(conn, aid)
    assert before["final"] == "hard"
    assert http("POST", path, {"question": "Why did I get that result?"})[0] == 200
    assert f"Grade: {verdict}" in fake.prompts[-1]
    assert session.feedback(conn, aid) == before


def test_tutor_sees_the_follow_up_and_previous_exchange(http, conn, fake):
    fake.probe = "Which comes first?"
    _, aid, path = review(conn, "close, Y only")
    session.answer_probe(conn, aid, "I guessed Y")
    session.drain()
    before = session.feedback(conn, aid)
    assert before["probe"]["status"] == "wrong"
    calls = len(fake.prompts)
    question = "I disagree. Why does order matter?"
    status, reply = http("POST", path, {"question": question})
    assert status == 200
    assert fake.probe in fake.prompts[-1] and "I guessed Y" in fake.prompts[-1]
    assert "Grade: failed" in fake.prompts[-1]
    assert "at most two short sentences" in fake.prompts[-1]
    assert http("POST", path, {"question": "Can you give an example?"})[0] == 200
    prompt = fake.prompts[-1]
    assert prompt.index(question) < prompt.index(reply["sections"][0]["text"])
    assert len(fake.prompts) == calls + 2
    assert session.feedback(conn, aid) == before


def test_tutor_does_not_repeat_an_earlier_attempt_on_a_retry(http, conn, fake):
    sid, aid, path = review(conn, "wrong")
    question = "Does the order matter?"
    status, reply = http("POST", path, {"question": question})
    assert status == 200
    assert session.feedback(conn, aid)["final"] == "again"
    retry = session.next_step(conn, sid)
    assert retry["retry"]
    path = f"/steps/{retry['step_id']}/confusing"
    assert http("POST", path, {"question": "What am I being asked?"})[0] == 200
    prompt = fake.prompts[-1]
    assert question not in prompt
    assert reply["sections"][0]["text"] not in prompt
