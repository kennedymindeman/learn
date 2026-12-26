"""Answering speed never changes a rating (#159)."""

from datetime import timedelta

import pytest
from fsrs import Rating

from learn import session, store

QUICK = {
    "input_mode": "typed",
    "rendered_at": 10,
    "first_input_at": 11,
    "recall_end_at": 12,  # iPhone build 300 still sends it
    "submitted_at": 12,
}
SLOW = QUICK | {"first_input_at": 90, "recall_end_at": 400, "submitted_at": 400}


@pytest.mark.parametrize("client", [QUICK, SLOW])
@pytest.mark.parametrize(
    "kind, options", [("free", None), ("exact", None), ("mc", ["right", "wrong"])]
)
def test_a_pass_is_good_however_long_it_took(conn, fake, client, kind, options):
    cid = store.add_card(
        conn, "Q", "right", "s", idea_units=["u"], kind=kind, options=options
    )
    at = store.now() - timedelta(days=10)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin="lesson")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "right", client)["attempt_id"]
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["proposed"] == fb["final"] == "good"
    assert session.next_step(conn, sid) is None
    assert (
        conn.execute(
            "SELECT rating FROM review_logs WHERE attempt_id = ?", (aid,)
        ).fetchone()[0]
        == Rating.Good
    )
