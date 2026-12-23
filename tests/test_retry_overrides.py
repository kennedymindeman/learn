import pytest
from test_session import first_question, graduate_old, right

from learn import lessons, session, store


def live_retries(conn, cid):
    return conn.execute(
        "SELECT count(*) FROM steps WHERE retry = 1 AND served_at IS NULL"
        " AND card_id = ?",
        (cid,),
    ).fetchone()[0]


def answer_retry(conn, sid, cid, answer):
    """Answer cards until this one's retry is served, answer that, and move on."""
    while step := session.next_step(conn, sid):
        if step["kind"] != "question":
            continue
        mine = step["card_id"] == cid
        text = answer if mine else right(store.get_card(conn, step["card_id"]))
        aid = session.submit(conn, sid, step["step_id"], text)["attempt_id"]
        session.drain()
        if mine:
            graduate_old(conn, "Another")  # due, so a new retry isn't served at once
            session.next_step(conn, sid)
            return aid
    raise AssertionError("the retry was never served")


# A second-reading Hard on a scheduled card is a pass, so it queues no retry.
@pytest.mark.parametrize(
    "scheduled, second_reading", [(False, False), (False, True), (True, False)]
)
def test_override_after_a_missed_retry_drops_and_restores_one_retry(
    conn, fake, scheduled, second_reading
):
    """#67: the first answer's grade decides whether its retry, and that retry's, exist."""
    if scheduled:
        graduate_old(conn, "Q")
    else:
        lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    cid = step["card_id"]
    fake.other_reading = "another reading" if second_reading else None
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    fake.other_reading = None
    missed = session.feedback(conn, aid)["final"]
    assert missed == ("hard" if second_reading else "again")
    answer_retry(conn, sid, cid, "wrong")
    before = store.get_card(conn, cid)["due"]
    assert live_retries(conn, cid) == 1

    for _ in range(2):
        assert session.set_grade(conn, aid, "good")["rescheduled"]
        assert store.get_card(conn, cid)["fsrs_card"] and live_retries(conn, cid) == 0
        assert session.set_grade(conn, aid, missed)["rescheduled"]
        assert (
            store.get_card(conn, cid)["due"] == before and live_retries(conn, cid) == 1
        )


def test_override_after_a_passed_retry_queues_no_other(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    cid = step["card_id"]
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    answer_retry(conn, sid, cid, right(store.get_card(conn, cid)))
    before = store.get_card(conn, cid)["due"]
    assert before
    for grade in ("good", "again"):
        session.set_grade(conn, aid, grade)
        assert (
            store.get_card(conn, cid)["due"] == before and live_retries(conn, cid) == 0
        )


@pytest.mark.parametrize("passes", [False, True])
def test_an_open_retry_answered_after_the_miss_was_set_to_good(conn, fake, passes):
    """The retry was on screen at the override, so its answer changes nothing then.
    Setting the miss back makes it count: a graduation, or one more retry."""
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    cid = step["card_id"]
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    while (step := session.next_step(conn, sid)).get("card_id") != cid or not step.get(
        "retry"
    ):
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            session.submit(conn, sid, step["step_id"], right(card))
            session.drain()
    session.set_grade(conn, aid, "good")
    good_due = store.get_card(conn, cid)["due"]
    answer = right(store.get_card(conn, cid)) if passes else "wrong"
    session.submit(conn, sid, step["step_id"], answer)
    session.drain()
    graduate_old(conn, "Another")  # due, so a new retry isn't served at once
    session.next_step(conn, sid)
    assert store.get_card(conn, cid)["due"] == good_due and live_retries(conn, cid) == 0
    session.set_grade(conn, aid, "again")
    assert bool(store.get_card(conn, cid)["fsrs_card"]) == passes
    assert live_retries(conn, cid) == (not passes)
    session.set_grade(conn, aid, "good")
    assert store.get_card(conn, cid)["fsrs_card"] and live_retries(conn, cid) == 0
