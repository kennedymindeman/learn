"""Correctness on the review page is distinct from the internal difficulty rating."""

from datetime import timedelta

import pytest
from fsrs import Rating

from learn import llm, session, store


@pytest.mark.parametrize(
    "second, incomplete", [("Y", False), ("y.", False), ("Z", True), (None, True)]
)
def test_feedback_identifies_omitted_and_renamed_ideas(
    conn, monkeypatch, second, incomplete
):
    cid = store.add_card(conn, "Name both", "X, Y", "s", idea_units=["X", "Y"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    marks = [{"unit": "X", "present": True}]
    if second:
        marks.append({"unit": second, "present": True})
    reply = {"idea_units": marks, "verdict": "pass", "grade": "hard"}
    reply["doubt"] = "something"
    monkeypatch.setattr(llm, "ask", lambda prompt: (reply, "fake"))
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "X and something")["attempt_id"]
    session.drain()
    feedback = session.feedback(conn, aid)
    assert feedback["final"] == "hard"
    assert feedback["incomplete"] is incomplete
    assert feedback["other_reading"] is None
    if incomplete:
        assert "Y" in feedback["note"]
        assert {"unit": "Y", "present": False} in feedback["idea_units"]
    store.edit_card(conn, cid, explanation="An updated explanation.")
    assert session.feedback(conn, aid)["incomplete"] is incomplete
    assert session.set_grade(conn, aid, "good")["final"] == "good"
