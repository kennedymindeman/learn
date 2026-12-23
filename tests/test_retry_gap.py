"""A missed card comes back after three others in the same session (issue 138)."""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from fsrs import Rating

from learn import grading, session, store


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """Each reading is a second after the last, so no two cards are served at one time."""
    at = [datetime(2026, 12, 22, 18, tzinfo=UTC)]

    def now():
        at[0] += timedelta(seconds=1)
        return at[0]

    monkeypatch.setattr(store, "now", now)
    return at


def due(conn, prompts):
    """A due review per letter, served in this order: each was last seen longer ago."""
    for prompt in prompts:
        n = conn.execute("SELECT count(*) FROM cards").fetchone()[0]
        cid = store.add_card(conn, prompt, "A", "test", idea_units=["u"])
        at = store.now() - timedelta(days=60 - n)
        store.record_review(conn, cid, Rating.Good, "", at=at, origin="import")


def play(conn, sid, answers=()):
    """Answer cards until none is left, or one per given answer, "x" for a miss. Returns
    the cards served, a retry's in lower case."""
    served, answers = "", iter(answers or "." * 50)
    for given in answers:
        step = session.next_step(conn, sid)
        if step is None:
            break
        served += step["prompt"].lower() if step["retry"] else step["prompt"]
        session.submit(conn, sid, step["step_id"], "wrong" if given == "x" else "right")
        session.drain()
    return served


def test_a_miss_returns_after_three_other_cards_before_due_reviews(conn, fake):
    due(conn, "ABCDEFG")
    assert play(conn, session.start(conn), "x.........") == "ABCDaEFG"


def test_several_misses_in_a_row_each_keep_their_gap(conn, fake):
    due(conn, "ABCDEFG")
    assert play(conn, session.start(conn), "xxx.......") == "ABCDabcEFG"


def test_a_missed_retry_waits_the_same_gap_again(conn, fake):
    due(conn, "ABCDEFGHI")
    assert play(conn, session.start(conn), "x...x.......") == "ABCDaEFGaHI"


def test_a_miss_returns_early_when_the_cards_run_out(conn, fake):
    due(conn, "ABC")
    assert play(conn, session.start(conn), ".x....") == "ABCb"


@pytest.mark.parametrize("how", ["ended", "idle", "resumed"])
def test_retries_left_over_follow_the_due_reviews(conn, fake, clock, how):
    due(conn, "ABCDEFGH")
    old = session.start(conn)
    assert play(conn, old, "xxx") == "ABC"
    session.next_step(conn, old)  # moves on from C, and D goes back unanswered
    if how == "ended":
        session.end(conn, old)
    else:
        clock[0] += session.STALE_AFTER
    sid = old if how == "resumed" else session.start(conn)  # the phone reopens its own
    # D is missed here, so only its retry comes ahead of the due reviews.
    assert play(conn, sid, "x..........") == "DEFGdHabc"


def test_a_live_sessions_retry_follows_another_sessions_due_reviews(conn, fake):
    due(conn, "ABCDEFGH")
    old = session.start(conn)
    assert play(conn, old, "x...") == "ABCD"
    assert play(conn, session.start(conn), "......") == "EFGHa"


def test_a_leftover_retry_taken_back_still_follows_the_due_reviews(
    conn, fake, monkeypatch
):
    due(conn, "ABCDE")
    old = session.start(conn)
    assert play(conn, old, "x") == "A"
    session.next_step(conn, old)
    session.end(conn, old)
    sid = session.start(conn)
    assert play(conn, sid, "....") == "BCDE"
    step = session.next_step(conn, sid)
    assert step["prompt"] == "A" and step["retry"]
    due(conn, "FG")
    with monkeypatch.context() as m:  # a due card would now reveal it
        m.setattr(session.reading, "held_back", lambda conn: {step["card_id"]})
        assert play(conn, sid, ".") == "F"
    assert play(conn, sid) == "Ga"


def test_a_retry_is_no_review_and_is_served_past_the_cap(conn, fake, monkeypatch):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 5)
    due(conn, "ABCDEFGH")
    sid = session.start(conn)
    # Its first retry takes no slot: E is still the fifth review. The second is past the cap.
    assert play(conn, sid, "x...x.........") == "ABCDaEa"
    logs = conn.execute(
        "SELECT count(*) FROM review_logs WHERE origin = 'review'"
    ).fetchone()[0]
    assert logs == 5


def test_a_ready_retry_is_served_once_the_cap_is_reached(conn, fake, monkeypatch):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 4)
    due(conn, "ABCDEFGH")
    assert play(conn, session.start(conn), "x.........") == "ABCDa"


def slow_miss(conn, monkeypatch):
    """A session whose first card, A, is a miss with its grade held until the event."""
    gate, real = threading.Event(), grading.grade

    def grade(card, answer):
        if answer == "slow":
            assert gate.wait(30)
        return real(card, answer)

    monkeypatch.setattr(grading, "grade", grade)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "slow")["attempt_id"]
    return sid, aid, gate


def pass_without_waiting(conn, sid, n):
    served = ""
    for _ in range(n):
        step = session.next_step(conn, sid)
        served += step["prompt"]
        session.submit(conn, sid, step["step_id"], "right")
    return served


@pytest.mark.parametrize("others, rest", [(2, "DaEFGH"), (3, "aEFGH"), (5, "aGH")])
def test_a_late_grade_counts_the_gap_from_the_miss(
    conn, fake, monkeypatch, others, rest
):
    due(conn, "ABCDEFGH")
    sid, aid, gate = slow_miss(conn, monkeypatch)
    assert pass_without_waiting(conn, sid, others) == "BCDEFGH"[:others]
    assert session.feedback(conn, aid)["grade_status"] == "pending"
    gate.set()
    session.drain()
    assert play(conn, sid) == rest


def test_a_late_grade_in_a_section_break_counts_from_its_arrival(
    conn, fake, monkeypatch
):
    due(conn, "ABCDEFGH")
    sid, _, gate = slow_miss(conn, monkeypatch)
    pass_without_waiting(conn, sid, 2)
    monkeypatch.setattr(session.reading, "section_of", lambda conn, sid: 1)
    gate.set()
    session.drain()
    queued = conn.execute("SELECT queued_at_serial FROM steps WHERE retry = 1")
    assert queued.fetchone()[0] == 3


def test_a_miss_overridden_to_a_pass_is_not_asked_again(conn, fake):
    due(conn, "ABCDEF")
    sid = session.start(conn)
    assert play(conn, sid, "x..") == "ABC"
    aid = conn.execute("SELECT min(id) FROM attempts").fetchone()[0]
    session.set_grade(conn, aid, "good")
    assert play(conn, sid) == "DEF"


def test_a_pass_overridden_to_a_miss_waits_from_the_override(conn, fake):
    due(conn, "ABCDEFGH")
    sid = session.start(conn)
    assert play(conn, sid, "...") == "ABC"
    aid = conn.execute("SELECT min(id) FROM attempts").fetchone()[0]
    session.set_grade(conn, aid, "again")
    assert play(conn, sid) == "DEFaGH"


def test_two_next_calls_at_once_serve_one_retry(conn, fake):
    due(conn, "ABCDEF")
    sid = session.start(conn)
    assert play(conn, sid, "x...") == "ABCD"
    barrier, steps = threading.Barrier(2), []

    def move_on():
        own = store.connect()
        barrier.wait()
        steps.append(session.next_step(own, sid))
        own.close()

    threads = [threading.Thread(target=move_on) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    again = session.next_step(conn, sid)  # as after a lost reply
    assert [s["step_id"] for s in steps] == [again["step_id"]] * 2
    assert again["prompt"] == "A" and again["retry"]
    assert play(conn, sid) == "aEF"
