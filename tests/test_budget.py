"""The gate between lessons (learn#67): an FSRS forecast of daily review time, with the
next lesson's new cards, against a review-time budget that follows how often due reviews
get done. A started lesson always finishes."""

from datetime import date, datetime, timedelta, timezone

from fsrs import Rating

from learn import grading, lessons, session, store, streak

DAY0 = date(2026, 11, 2)


def at(day: int, hour: int = 12) -> datetime:
    return datetime(
        DAY0.year, DAY0.month, DAY0.day, hour, tzinfo=timezone.utc
    ) + timedelta(days=day)


def clock(monkeypatch, when):
    now = [when]
    monkeypatch.setattr(store, "now", lambda: now[0])
    return now


def start_budget(conn, day=DAY0):
    store.set_timezone(conn, "UTC")
    with conn:
        conn.execute(
            "UPDATE settings SET value = ? WHERE key = 'budget_start'",
            (day.isoformat(),),
        )


def old_cards(conn, n, days):
    """n cards graduated `days` ago."""
    for i in range(n):
        cid = store.add_card(conn, f"Q{i}", "A", "s", idea_units=["u"])
        store.record_review(
            conn,
            cid,
            Rating.Good,
            "",
            at=store.now() - timedelta(days=days),
            origin="lesson",
        )


def due_on(conn, day, hour=10):
    """A card that falls due at `hour` on `day`."""
    cid = store.add_card(conn, f"Q{day}-{hour}", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=at(day - 2, hour), origin="lesson"
    )
    assert store.get_card(conn, cid)["due"] == at(day, hour).isoformat()
    return cid


def pass_card(conn, cid, when):
    """He passes the card at `when`, and it isn't due again for 16 days."""
    card, _ = store.record_review(conn, cid, Rating.Good, "", at=when)
    card.due = when + timedelta(days=16)
    with conn:
        conn.execute(
            "UPDATE cards SET fsrs_card = ?, due = ? WHERE id = ?",
            (card.to_json(), card.due.isoformat(), cid),
        )


def cleared(conn, days):
    """Each of `days`, a card falls due and is passed an hour later."""
    for d in days:
        pass_card(conn, due_on(conn, d), at(d, 11))


def right(card):
    return card["answer"] if card["kind"] in ("exact", "mc") else "the right idea"


def test_a_lesson_starts_when_its_forecast_fits_the_budget(conn, fake, monkeypatch):
    clock(monkeypatch, at(0))
    start_budget(conn)
    lessons.create(conn, "t")
    bar = session.lesson_bar(conn)
    assert bar["opens"] == "now"
    assert bar["budget"]["minutes"] == session.BUDGET_START == 15
    assert 0 < bar["budget"]["forecast"]["minutes"] <= 15
    assert session.next_step(conn, session.start(conn)) and session._started_lesson(
        conn
    )


def test_a_lesson_waits_when_its_forecast_passes_the_budget(conn, fake, monkeypatch):
    clock(monkeypatch, at(0))
    start_budget(conn)
    old_cards(conn, 150, days=1)  # none due today; all due again within the first week
    lid = lessons.create(conn, "t")
    assert session.forecast(conn)["minutes"] > 15
    bar = session.lesson_bar(conn)
    assert bar["opens"] == "tomorrow" and session.opens(conn, lid) == "tomorrow"
    b = bar["budget"]
    assert b["forecast"]["minutes"] > b["minutes"] == 15
    # The working behind the number, never a count of cards: the busiest week and the
    # seconds a review takes.
    assert b["forecast"] == {
        "minutes": b["forecast"]["minutes"],
        "seconds_per_review": 45,
        "week_from": "2026-11-03",
    }
    assert session.next_step(conn, session.start(conn)) is None  # nothing new today
    monkeypatch.setattr(session, "BUDGET_START", 60)  # a bigger budget fits it
    assert session.lesson_bar(conn)["opens"] == "now"


def test_a_started_lesson_finishes_past_the_budget_and_the_review_cap(
    conn, fake, monkeypatch
):
    clock(monkeypatch, at(0))
    start_budget(conn)
    lid = lessons.create(conn, "t")
    sid = session.start(conn)
    assert session.next_step(conn, sid) and session._started_lesson(conn)
    monkeypatch.setattr(session, "BUDGET_START", 0)  # nothing new fits any more
    old_cards(conn, 3, days=10)  # due now, past a review cap of zero
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 0)
    while step := session.next_step(conn, sid):
        if step["kind"] == "question":
            session.submit(
                conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
            )
            session.drain()
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE lesson_id = ? AND served_at IS NULL",
            (lid,),
        ).fetchone()[0]
        == 0
    )


def test_the_budget_drops_after_a_day_with_reviews_left_undone(conn, monkeypatch):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    old_cards(conn, 1, days=10)  # due since before day 0
    assert session.budget(conn)["minutes"] == 15
    now[0] = at(1)  # day 0 ended with it still due
    b = session.budget(conn)
    assert b["minutes"] == 12
    assert (
        b["reason"] == "Lowered from 15 to 12 min: reviews were left undone on Nov 2."
    )
    now[0] = at(4)
    assert session.budget(conn)["minutes"] == 6  # 12, 10, 8, then 6 on day 3
    now[0] = at(30)
    assert session.budget(conn)["minutes"] == session.BUDGET_MIN == 5


def test_a_card_that_comes_due_late_in_the_day_and_waits_past_04_00_counts_undone(
    conn, monkeypatch
):
    now = clock(monkeypatch, at(0, 1))
    start_budget(conn)
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(conn, cid, Rating.Good, "", at=at(-2, 23), origin="lesson")
    due = datetime.fromisoformat(store.get_card(conn, cid)["due"])
    assert (
        at(0, 0) < due < at(1, 0)
    )  # due late on day 0, reviewed after its day ended at 04:00
    store.record_review(conn, cid, Rating.Good, "", at=at(1, 5))
    now[0] = at(2)
    b = session.budget(conn)
    assert b == {
        "minutes": 12,
        "reason": "Lowered from 15 to 12 min: reviews were left undone on Nov 2.",
    }


def test_a_card_that_comes_due_after_the_days_last_answer_counts_toward_the_next_day(
    conn, fake, monkeypatch
):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    morning, afternoon = due_on(conn, 1, 10), due_on(conn, 1, 15)
    for d, card in ((1, morning), (2, afternoon)):  # one noon session a day
        now[0] = at(d)
        sid = session.start(conn)
        step = session.next_step(conn, sid)
        assert step["card_id"] == card
        session.submit(conn, sid, step["step_id"], right(store.get_card(conn, card)))
        session.drain()
        assert session.next_step(conn, sid) is None
    now[0] = at(3)
    assert session.budget(conn)["minutes"] == 15


def test_an_answer_at_two_am_counts_toward_the_day_before(conn, fake, monkeypatch):
    """The budget's day is the streak's (streak.review_day): it ends at 04:00, not midnight."""
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    card = due_on(conn, 0)
    now[0] = at(1, 2)  # day 0 isn't over yet, so it hasn't been judged
    assert session.budget(conn) == {
        "minutes": 15,
        "reason": "Starting budget: no change yet.",
    }
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert step["card_id"] == card
    session.submit(conn, sid, step["step_id"], right(store.get_card(conn, card)))
    session.drain()
    assert session.next_step(conn, sid) is None  # applies the grade
    assert streak.today_status(conn)["reviewed_today"]  # the streak agrees: still day 0
    now[0] = at(2)
    assert session.budget(conn)["minutes"] == 15  # day 0's card was done on day 0


def test_a_skipped_day_with_a_card_coming_due_lowers_it_and_restarts_the_raise(
    conn, monkeypatch
):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    cleared(conn, range(6))
    late = due_on(conn, 6)  # due on day 6, nothing reviewed that day
    pass_card(conn, late, at(7, 5))
    cleared(conn, range(7, 13))
    now[0] = at(7)
    assert session.budget(conn)["reason"] == (
        "Lowered from 15 to 12 min: reviews were left undone on Nov 8."
    )
    now[0] = at(13)
    assert (
        session.budget(conn)["minutes"] == 12
    )  # six cleared days since the skipped one
    cleared(conn, [13])
    now[0] = at(14)
    assert session.budget(conn)["minutes"] == 13


def test_a_day_with_nothing_due_neither_lowers_it_nor_counts_toward_a_raise(
    conn, monkeypatch
):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    cleared(conn, [0, 1, 2, 5, 6, 7, 8])  # nothing due on days 3 and 4
    now[0] = at(8)
    assert session.budget(conn)["minutes"] == 15
    now[0] = at(9)
    assert session.budget(conn)["minutes"] == 16


def test_paused_days_neither_lower_it_nor_count_toward_a_raise(conn, monkeypatch):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    now[0] = at(6, 0)
    streak.add_pause(conn, DAY0 + timedelta(days=6), DAY0 + timedelta(days=7))
    cleared(conn, range(6))
    left = due_on(conn, 6)  # due in the pause and left until it ends
    pass_card(conn, left, at(8, 9))
    cleared(conn, [8])
    now[0] = at(8)
    assert session.budget(conn)["minutes"] == 15
    now[0] = at(9)
    assert session.budget(conn)["minutes"] == 16


def test_an_answer_waiting_on_a_grade_counts_done_when_it_arrived(
    conn, fake, monkeypatch
):
    now = clock(monkeypatch, at(0, 20))
    start_budget(conn)
    old_cards(conn, 1, days=10)  # due since before day 0

    def broken(card, answer):
        raise RuntimeError("grader down")

    monkeypatch.setattr(grading, "grade", broken)  # stuck waiting on a manual grade
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    assert session.feedback(conn, aid)["needs_grade"]
    now[0] = at(1)
    assert session.budget(conn)["minutes"] == 15
    session.set_grade(conn, aid, "good")
    assert session.budget(conn)["minutes"] == 15


def test_a_review_recorded_after_midnight_for_yesterday_updates_todays_budget(
    conn, monkeypatch
):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    old_cards(conn, 1, days=10)
    now[0] = at(1)
    assert session.budget(conn)["minutes"] == 12
    cid = conn.execute("SELECT id FROM cards").fetchone()[0]
    store.record_review(
        conn, cid, Rating.Good, "", at=at(0, 20)
    )  # a grade landing late
    assert session.budget(conn)["minutes"] == 15


def test_the_budget_rises_slowly_while_reviews_are_cleared_every_day(conn, monkeypatch):
    now = clock(monkeypatch, at(0))
    start_budget(conn)
    cleared(conn, range(6))
    now[0] = at(6)
    assert session.budget(conn)["minutes"] == 15  # six cleared days: not yet
    cleared(conn, [6])
    now[0] = at(7)
    b = session.budget(conn)
    assert b["minutes"] == 16
    assert b["reason"] == (
        "Raised from 15 to 16 min: due reviews were all done 7 days running,"
        " through Nov 8."
    )
    now[0] = at(9)  # days with nothing due change nothing
    assert session.budget(conn)["minutes"] == 16


def test_history_before_the_budget_started_does_not_count(conn, monkeypatch):
    now = clock(monkeypatch, at(0))
    start_budget(conn, DAY0 + timedelta(days=5))
    old_cards(conn, 1, days=10)
    now[0] = at(5, 20)
    assert session.budget(conn) == {
        "minutes": 15,
        "reason": "Starting budget: no change yet.",
    }
