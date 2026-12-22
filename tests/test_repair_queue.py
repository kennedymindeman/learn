"""Approved card repairs in the review queue."""

from datetime import timedelta

from fsrs import Rating

from learn import reading, session, store


def scheduled(conn, prompt, days=10):
    cid = store.add_card(conn, prompt, "A", "test", idea_units=["answer"])
    store.record_review(
        conn,
        cid,
        Rating.Good,
        "",
        origin="import",
        at=store.now() - timedelta(days=days),
    )
    return cid


def answer(conn, sid, step, given="right"):
    aid = session.submit(conn, sid, step["step_id"], given)["attempt_id"]
    session.drain()
    return conn.execute("SELECT * FROM attempts WHERE id=?", (aid,)).fetchone()


def approve(conn, sid, step, split=False):
    att = answer(conn, sid, step, "wrong")
    ids = [att["card_id"]]
    if split:
        ids.append(scheduled(conn, "second", days=0))
    with conn:
        store.edit_card(conn, ids[0], prompt="first", keep_state=True, commit=False)
        conn.execute("UPDATE attempts SET settled=1 WHERE id=?", (att["id"],))
        session.queue_repair(conn, att, ids)
    return ids


def test_split_returns_before_due_cards_with_a_gap_before_each(conn, fake):
    original = scheduled(conn, "old", 30)
    rest = {scheduled(conn, str(i)) for i in range(8)}
    sid = session.start(conn)
    first, second = approve(conn, sid, session.next_step(conn, sid), split=True)
    assert first == original
    assert session.reviews_due(conn) == len(rest) + 2
    for expected in (first, second):
        for _ in range(3):
            step = session.next_step(conn, sid)
            rest.remove(step["card_id"])
            answer(conn, sid, step)
        step = session.next_step(conn, sid)
        assert step["card_id"] == expected
        answer(conn, sid, step)
    assert session.next_step(conn, sid)["card_id"] in rest
    assert [
        row[0]
        for row in conn.execute(
            "SELECT card_id FROM review_logs WHERE origin='review' AND card_id IN (?,?)",
            (first, second),
        )
    ] == [first]


def test_gap_survives_replacing_a_session_and_releasing_an_unanswered_repair(
    conn, fake
):
    original = scheduled(conn, "old", 30)
    for i in range(4):
        scheduled(conn, str(i))
    sid = session.start(conn)
    approve(conn, sid, session.next_step(conn, sid))
    for _ in range(3):
        step = session.next_step(conn, sid)
        assert step["card_id"] != original
        answer(conn, sid, step)
        sid = session.start(conn, replaces=sid)
    step = session.next_step(conn, sid)
    assert step["card_id"] == original
    sid = session.start(conn, replaces=sid)
    assert session.next_step(conn, sid)["step_id"] == step["step_id"]


def test_no_other_cards_defers_siblings_to_separate_sessions(conn, fake):
    scheduled(conn, "old")
    sid = session.start(conn)
    for expected in approve(conn, sid, session.next_step(conn, sid), split=True):
        assert session.next_step(conn, sid) is None
        sid = session.start(conn, replaces=sid)
        step = session.next_step(conn, sid)
        assert step["card_id"] == expected
        answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.reviews_due(conn) == 0


def test_repairing_an_ordinary_retry_does_not_score_the_card_twice(conn, fake):
    cid = scheduled(conn, "old")
    sid = session.start(conn)
    answer(conn, sid, session.next_step(conn, sid), "wrong")
    retry = session.next_step(conn, sid)
    assert retry["retry"]
    approve(conn, sid, retry)
    state = store.get_card(conn, cid)["fsrs_card"]
    sid = session.start(conn, replaces=sid)
    answer(conn, sid, session.next_step(conn, sid))
    assert session.next_step(conn, sid) is None
    assert store.get_card(conn, cid)["fsrs_card"] == state


def test_ready_repair_respects_reveal_order_without_consuming_a_new_daily_slot(
    conn, fake, monkeypatch
):
    cid = scheduled(conn, "old", 30)
    for i in range(5):
        scheduled(conn, str(i))
    sid = session.start(conn)
    approve(conn, sid, session.next_step(conn, sid))
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 5)
    held = {cid}
    monkeypatch.setattr(reading, "held_back", lambda _: held)
    for _ in range(4):
        other = session.next_step(conn, sid)
        assert other["card_id"] != cid
        answer(conn, sid, other)
    held.clear()
    step = session.next_step(conn, sid)
    assert step["card_id"] == cid
    answer(conn, sid, step)
    assert session.next_step(conn, sid) is None
    assert session.reviews_due(conn) == 0
