import json
import sqlite3
import threading
from datetime import datetime, timedelta

import pytest
from fsrs import Rating

from learn import checks, grading, lessons, reading, session, store

CLIENT = {"rendered_at": 10.0, "submitted_at": 40.0, "input_mode": "typed"}
GUESS = {
    "options": [
        "Callers that go through the math module",
        "Earlier from-imports of sqrt",
        "Callers running in another thread",
    ],
    "answer": "Earlier from-imports of sqrt",
}


def right(card):
    return card["answer"] if card["kind"] in ("exact", "mc") else "the right idea"


def run(conn, sid, miss=()):
    """Answer every card served, missing cards in `miss` once. Returns attempt ids."""
    missed, attempts = set(), []
    while step := session.next_step(conn, sid):
        if step["kind"] != "question":
            continue
        card = store.get_card(conn, step["card_id"])
        m = card["prompt"] in miss and card["id"] not in missed
        missed |= {card["id"]} if m else set()
        out = session.submit(
            conn, sid, step["step_id"], "wrong" if m else right(card), CLIENT
        )
        session.drain()
        attempts.append(out["attempt_id"])
    return attempts


def first_question(conn, sid):
    while (step := session.next_step(conn, sid))["kind"] != "question":
        pass
    return step


def graduate_old(conn, prompt, days=10, **kw):
    cid = store.add_card(conn, prompt, "A", "s", idea_units=["u"], **kw)
    store.record_review(
        conn,
        cid,
        Rating.Good,
        "",
        at=store.now() - timedelta(days=days),
        origin="lesson",
    )
    return cid


MISS = "What does a wrapper do after its extra behavior?"


def test_lesson_graduates_each_card_once_and_retries_are_not_reviews(conn, fake):
    lessons.create(conn, "monkey patching")
    attempts = run(conn, session.start(conn), miss={MISS})

    cards = conn.execute("SELECT * FROM cards").fetchall()
    assert all(c["fsrs_card"] for c in cards)
    logs = conn.execute("SELECT * FROM review_logs").fetchall()
    # One graduation per card, all from the lesson; the miss and its retry log no review.
    assert len(logs) == len(cards) == 6 and {l["origin"] for l in logs} == {"lesson"}
    ratings = {store.get_card(conn, l["card_id"])["kind"]: l["rating"] for l in logs}
    assert ratings["free"] == Rating.Good and ratings["mc"] == Rating.Hard
    assert len(attempts) == 7
    assert (
        conn.execute(
            "SELECT count(*) FROM items WHERE completed_at IS NOT NULL"
        ).fetchone()[0]
        == 3
    )


def test_retry_waits_for_the_gap(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    order = []
    missed = None
    while step := session.next_step(conn, sid):
        order.append(step["card_id"] if step["kind"] == "question" else step["kind"])
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            miss = missed is None and card["kind"] == "free"
            missed = card["id"] if miss else missed
            session.submit(conn, sid, step["step_id"], "wrong" if miss else right(card))
            session.drain()
    i, j = order.index(missed), len(order) - 1 - order[::-1].index(missed)
    assert j - i - 1 >= session.RETRY_GAP


def test_grade_applies_only_after_moving_on(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    assert "answer" not in step and "explanation" not in step
    card = store.get_card(conn, step["card_id"])
    out = session.submit(conn, sid, step["step_id"], right(card))
    # Reference and explanation come back at once, before the grade.
    assert (out["reference"], out["explanation"]) == (
        card["answer"],
        card["explanation"],
    )
    session.drain()
    fb = session.feedback(conn, out["attempt_id"])
    assert fb["grade_status"] == "done" and fb["final"] == "good" and not fb["applied"]
    assert store.get_card(conn, card["id"])["fsrs_card"] is None
    session.next_step(conn, sid)
    fb = session.feedback(conn, out["attempt_id"])
    assert fb["applied"] and fb["graduated"] and fb["next_review"]


def test_grade_arriving_after_moving_on_applies_then(conn, fake, monkeypatch):
    gate = threading.Event()
    real = grading.grade
    monkeypatch.setattr(grading, "grade", lambda c, a: gate.wait(5) and real(c, a))
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    card = store.get_card(conn, step["card_id"])
    aid = session.submit(conn, sid, step["step_id"], right(card))["attempt_id"]
    session.next_step(conn, sid)  # moved on while grading runs
    assert session.feedback(conn, aid)["grade_status"] == "pending"
    gate.set()
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["applied"] and fb["graduated"]


def test_override_before_moving_on_replaces_the_proposal(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    card = store.get_card(conn, step["card_id"])
    aid = session.submit(conn, sid, step["step_id"], right(card))["attempt_id"]
    session.drain()
    session.set_grade(conn, aid, "again")
    session.next_step(conn, sid)
    fb = session.feedback(conn, aid)
    assert (fb["proposed"], fb["final"], fb["graduated"]) == ("good", "again", False)
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is None
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 1


def test_override_from_history_rewinds_and_reapplies(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    card = store.get_card(conn, step["card_id"])
    aid = session.submit(conn, sid, step["step_id"], right(card))["attempt_id"]
    session.drain()
    session.next_step(conn, sid)
    assert session.feedback(conn, aid)["graduated"]

    fb = session.set_grade(conn, aid, "again")
    assert fb["rescheduled"] and not fb["graduated"] and fb["final"] == "again"
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is None
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 1

    fb = session.set_grade(conn, aid, "good")
    assert fb["graduated"]
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 0


def test_override_from_history_follows_the_second_reading_rule(conn, fake):
    """#65: a lesson card right only under another reading is Hard and asked again, not
    graduated; overriding that Hard to Good graduates it, and Good back to Hard undoes it."""
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    fake.other_reading = '"later calls" can mean calls through a name bound before.'
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    session.next_step(conn, sid)
    fb = session.feedback(conn, aid)
    assert (fb["final"], fb["applied"], fb["graduated"]) == ("hard", True, False)

    def retries():
        return conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND card_id = ?",
            (step["card_id"],),
        ).fetchone()[0]

    assert retries() == 1

    fb = session.set_grade(conn, aid, "good")
    assert fb["rescheduled"] and fb["graduated"] and retries() == 0
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is not None

    fb = session.set_grade(conn, aid, "hard")
    assert fb["rescheduled"] and not fb["graduated"] and retries() == 1
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is None


def test_override_after_later_reviews_changes_only_the_grade(conn, fake):
    cid = graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    session.next_step(conn, sid)
    store.record_review(conn, cid, Rating.Good, "", at=store.now() + timedelta(days=5))
    fb = session.set_grade(conn, aid, "easy")
    assert fb["rescheduled"] is False and fb["final"] == "easy"


def test_review_override_reschedules(conn, fake):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    session.next_step(conn, sid)
    good_due = session.feedback(conn, aid)["next_review"]
    fb = session.set_grade(conn, aid, "easy")
    assert fb["rescheduled"] and fb["next_review"] > good_due
    assert [
        r[0]
        for r in conn.execute("SELECT rating FROM review_logs WHERE origin = 'review'")
    ] == [Rating.Easy]


def review_again(conn, monkeypatch, cid, answer="right X"):
    due = datetime.fromisoformat(store.get_card(conn, cid)["due"])
    at = max(store.now(), due + timedelta(days=1))
    monkeypatch.setattr(store, "now", lambda: at)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert step["card_id"] == cid
    aid = session.submit(conn, sid, step["step_id"], answer)["attempt_id"]
    session.drain()
    assert session.next_step(conn, sid) is None
    return aid


def test_an_override_cannot_commit_between_repeat_lookup_and_save(
    conn, fake, monkeypatch
):
    cid = graduate_old(conn, "Q")
    first = review_again(conn, monkeypatch, cid)
    original = grading.probe
    blocked = []

    def compete(*args):
        conn.execute("PRAGMA busy_timeout = 0")
        try:
            session.set_grade(conn, first, "hard")
        except sqlite3.OperationalError as exc:
            if "locked" not in str(exc):
                raise
            blocked.append(True)
        return original(*args)

    monkeypatch.setattr(grading, "probe", compete)
    second = review_again(conn, monkeypatch, cid)
    assert blocked == [True]
    assert session.feedback(conn, second)["final"] == "good"
    assert len(fake.prompts) == 1


def test_reordered_complete_marks_still_match(conn, fake, monkeypatch):
    cid = graduate_old(conn, "Q")
    store.edit_card(conn, cid, idea_units=["north", "east"])
    first = review_again(conn, monkeypatch, cid)
    marks = session.feedback(conn, first)["idea_units"]
    with conn:
        conn.execute(
            "UPDATE attempts SET idea_units = ? WHERE id = ?",
            (json.dumps(marks[::-1]), first),
        )
    review_again(conn, monkeypatch, cid)
    assert len(fake.prompts) == 1


def test_identical_good_answer_reuses_feedback_but_gets_its_own_review(
    conn, fake, monkeypatch
):
    cid = graduate_old(conn, "Q")
    first = review_again(conn, monkeypatch, cid)
    first_due = session.feedback(conn, first)["next_review"]
    second = review_again(conn, monkeypatch, cid)
    assert len(fake.prompts) == 1
    fb = session.feedback(conn, second)
    assert fb["final"] == "good" and fb["applied"] and fb["note"] == "ok"
    assert fb["idea_units"] == [{"unit": "u", "present": True}]
    assert fb["next_review"] > first_due
    assert session.set_grade(conn, second, "hard")["rescheduled"]
    assert session.feedback(conn, first)["final"] == "good"


@pytest.mark.parametrize(
    "change",
    [
        "case",
        "edit",
        "override",
        "prompt",
        "probe",
        "marks",
        "malformed",
        "disagreement",
    ],
)
def test_a_changed_or_disputed_answer_gets_a_fresh_grade(
    conn, fake, monkeypatch, change
):
    cid = graduate_old(conn, "Q")
    first = review_again(conn, monkeypatch, cid)
    if change == "edit":
        store.edit_card(conn, cid, explanation="More context.")
    elif change == "override":
        review_again(conn, monkeypatch, cid)
        session.set_grade(
            conn, first, "hard"
        )  # even the original behind a repeated grade
    elif change == "prompt":
        monkeypatch.setattr(grading, "PROMPT_VERSION", "new")
    elif change == "probe":
        with conn:
            conn.execute(
                "UPDATE attempts SET probe = '{}', probe_result = 'right' WHERE id = ?",
                (first,),
            )
    elif change in ("marks", "malformed"):
        marks = [] if change == "marks" else [{"unit": "u", "present": 1}]
        with conn:
            conn.execute(
                "UPDATE attempts SET idea_units = ? WHERE id = ?",
                (json.dumps(marks), first),
            )
    elif change == "disagreement":
        review_again(conn, monkeypatch, cid, "right Y")
    fake.stage2 = "easy"
    aid = review_again(
        conn, monkeypatch, cid, "right x" if change == "case" else "right X"
    )
    assert session.feedback(conn, aid)["final"] == "easy"


def test_reviews_come_first_lowest_retrievability(conn, fake):
    strong = graduate_old(conn, "strong", days=3)
    weak = graduate_old(conn, "weak", days=30)
    lessons.create(conn, "t")
    sid = session.start(conn)
    served = []
    while (step := session.next_step(conn, sid)) and len(served) < 3:
        served.append(step.get("card_id") or step["kind"])
        if step["kind"] == "question":
            session.submit(conn, sid, step["step_id"], "the right idea")
            session.drain()
    assert served == [weak, strong, "explain"]


def test_new_material_waits_while_reviews_are_past_the_review_cap(
    conn, fake, monkeypatch
):
    for i in range(3):
        graduate_old(conn, f"Q{i}")
    lessons.create(conn, "t")
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 2)
    sid = session.start(conn)
    kinds = []
    while step := session.next_step(conn, sid):
        kinds.append(step["kind"] if not step.get("lesson") else "lesson")
        if step["kind"] == "question":
            session.submit(conn, sid, step["step_id"], "the right idea")
            session.drain()
    # Two reviews (the cap), then nothing: a third card is still due, so no lesson cards.
    assert kinds == ["question", "question"]

    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 100)
    run(conn, session.start(conn))
    # Once the reviews are done the lesson starts and finishes in full, closing block included.
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE lesson_id IS NOT NULL"
            " AND served_at IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert (
        conn.execute(
            "SELECT count(*) FROM items WHERE completed_at IS NULL"
        ).fetchone()[0]
        == 0
    )


def test_a_lesson_past_the_budget_waits_for_the_next_day(conn, fake, monkeypatch):
    first = lessons.create(conn, "t")
    run(conn, session.start(conn))
    monkeypatch.setattr(
        checks, "NEAR_DUPLICATE", 1.01
    )  # the fake writes the same lesson twice
    monkeypatch.setattr(session, "BUDGET_START", 0)
    second = lessons.create(
        conn, "u"
    )  # generated today, but today's budget has no room
    assert session.next_step(conn, session.start(conn)) is None
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE lesson_id = ? AND served_at IS NOT NULL",
            (second,),
        ).fetchone()[0]
        == 0
    )
    real_now = store.now
    monkeypatch.setattr(store, "now", lambda: real_now() + timedelta(days=1))
    monkeypatch.setattr(session, "BUDGET_START", 15)  # tomorrow has room
    sid = session.start(conn)
    while (step := session.next_step(conn, sid)) and step.get("lesson") is False:
        session.submit(
            conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
        )
        session.drain()  # yesterday's reviews come first
    assert (
        conn.execute(
            "SELECT lesson_id FROM steps WHERE id = ?", (step["step_id"],)
        ).fetchone()[0]
        == second
        != first
    )


def test_answer_is_required(conn, fake):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    with pytest.raises(ValueError):
        session.submit(conn, sid, step["step_id"], "  \n ")
    assert session.next_step(conn, sid)["step_id"] == step["step_id"]  # served again


def test_attempt_logs_signals_and_grades(conn, fake):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    client = {
        "rendered_at": 1.5,
        "first_input_at": 2.0,
        "submitted_at": 9.0,
        "events": [{"type": "background", "at": 3.0}],
        "device": "iPhone14,7",
        "input_mode": "dictation",
        "edits": 2,
        "hints": 0,
        "confidence": 3,
    }
    aid = session.submit(conn, sid, step["step_id"], "the right idea", client)[
        "attempt_id"
    ]
    session.drain()
    session.set_grade(conn, aid, None, {"revealed_at": 10.0, "graded_at": 12.0})
    a = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    assert (
        a["rendered_at"],
        a["first_input_at"],
        a["submitted_at"],
        a["revealed_at"],
        a["graded_at"],
    ) == (1.5, 2.0, 9.0, 10.0, 12.0)
    assert (a["device"], a["input_mode"], a["edits"], a["hints"], a["confidence"]) == (
        "iPhone14,7",
        "dictation",
        2,
        0,
        3,
    )
    assert a["received_at"] and a["card_version"] == 1 and a["answer_len"] == 14
    assert a["proposed"] == a["final"] == Rating.Good
    assert a["prompt_version"] == grading.PROMPT_VERSION
    assert a["overridden_at"] is None


def test_estimates_are_minutes_never_counts(conn, fake):
    graduate_old(conn, "Q")
    lessons.create(conn, "t")
    est = session.estimate(conn)
    assert (
        set(est) == {"review_minutes", "lesson_minutes"} and est["review_minutes"] == 1
    )
    sid = session.start(conn)
    run(conn, sid)
    assert session.question_seconds(conn) == 30.0  # median of the client-timed attempts
    assert session.estimate(conn) == {"review_minutes": 0, "lesson_minutes": 0}
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'review'"
        ).fetchone()[0]
        == 1
    )


def test_override_of_a_miss_after_its_retry_graduated_adds_no_review(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    a1 = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    run(conn, sid)  # the retry passes and graduates the card
    before = [
        tuple(r)
        for r in conn.execute(
            "SELECT origin, attempt_id FROM review_logs WHERE card_id = ?",
            (step["card_id"],),
        )
    ]
    assert [o for o, _ in before] == ["lesson"]
    session.set_grade(conn, a1, "good")
    after = [
        tuple(r)
        for r in conn.execute(
            "SELECT origin, attempt_id FROM review_logs WHERE card_id = ?",
            (step["card_id"],),
        )
    ]
    assert after == before


def test_an_unsettled_retry_once_served_keeps_its_id(conn, fake):
    """A retry served, released by recovery, then dropped by an override: its row stays,
    taken back, so the next card never gets the id a client may still hold."""
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()
    retry = session.next_step(conn, sid)
    assert (
        retry["retry"]
        and retry["step_id"] == conn.execute("SELECT max(id) FROM steps").fetchone()[0]
    )
    session.end(conn, sid)
    session.recover(conn)  # shown, never answered: back in the queue, unserved
    assert session.set_grade(conn, aid, "good")["rescheduled"]
    row = conn.execute(
        "SELECT * FROM steps WHERE id = ?", (retry["step_id"],)
    ).fetchone()
    assert row and (row["session_id"], row["served_at"], row["retry"]) == (
        None,
        None,
        0,
    )
    assert row["done_at"]
    graduate_old(conn, "Another")
    s2 = session.start(conn)
    nxt = session.next_step(conn, s2)
    assert nxt["step_id"] > retry["step_id"]
    with pytest.raises(LookupError):  # the retry's answer, landing late
        session.submit(conn, sid, retry["step_id"], "the right idea")
    session.submit(conn, s2, nxt["step_id"], "the right idea")
    session.drain()
    assert (
        session.next_step(conn, s2) is None
    )  # the dropped retry is never served again


def test_applied_reviews_are_dated_at_the_attempt(conn, fake):
    cid = graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    session.next_step(conn, sid)
    received = conn.execute(
        "SELECT received_at FROM attempts WHERE id = ?", (aid,)
    ).fetchone()[0]
    session.set_grade(conn, aid, "easy")
    [at] = [
        r[0]
        for r in conn.execute(
            "SELECT reviewed_at FROM review_logs WHERE card_id = ? AND origin = 'review'",
            (cid,),
        )
    ]
    assert at == received


def test_override_to_again_rolls_back_item_completion(conn, fake):
    lessons.create(conn, "t")
    attempts = run(conn, session.start(conn))
    done = "SELECT count(*) FROM items WHERE completed_at IS NOT NULL"
    assert conn.execute(done).fetchone()[0] == 3
    session.set_grade(conn, attempts[0], "again")
    assert conn.execute(done).fetchone()[0] == 2
    assert (
        conn.execute(
            "SELECT count(*) FROM items WHERE completed_at IS NULL"
        ).fetchone()[0]
        == 1
    )


def test_override_racing_a_background_apply_leaves_one_review(conn, fake, monkeypatch):
    import time

    cid = graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    real = store.record_review

    def slow(*a, **kw):
        time.sleep(0.3)
        return real(*a, **kw)

    monkeypatch.setattr(store, "record_review", slow)
    mover = threading.Thread(target=lambda: session.next_step(store.connect(), sid))
    mover.start()
    time.sleep(0.1)  # the mover has claimed the attempt and is mid-review
    session.set_grade(conn, aid, "easy")
    mover.join()
    logs = [
        r[0]
        for r in conn.execute(
            "SELECT rating FROM review_logs WHERE card_id = ? AND origin = 'review'",
            (cid,),
        )
    ]
    assert logs == [Rating.Easy]


def test_one_review_makes_a_learning_day_even_with_more_due(conn, fake):
    for i in range(3):
        graduate_old(conn, f"Q{i}")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    session.next_step(conn, sid)  # two more are still due; he stops here
    reviews = "SELECT count(*) FROM review_logs WHERE origin = 'review'"
    assert conn.execute(reviews).fetchone()[0] == 1
    session.set_grade(conn, aid, "easy")  # re-applied: still one review
    assert conn.execute(reviews).fetchone()[0] == 1


# Stopping anywhere must not lose a card: a new session picks up what was left.


def test_a_answered_then_stopped_applies_in_the_next_session(conn, fake):
    cid = graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()  # saw the grade, then closed the app without moving on
    session.start(conn, replaces=sid)
    assert session.feedback(conn, aid)["applied"]
    assert cid not in [c["id"] for c in store.due_cards(conn)]


def test_b_unanswered_lesson_question_is_served_again(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)  # shown, never answered
    run(conn, session.start(conn, replaces=sid))
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is not None


def test_c_pending_retry_carries_to_the_next_session(conn, fake):
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    session.submit(conn, sid, step["step_id"], "wrong")
    session.drain()
    session.next_step(conn, sid)  # moved on: the retry is queued, then he stops
    run(conn, session.start(conn, replaces=sid))
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is not None


def test_e1_grade_lost_with_its_thread_is_redone(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    real_job = session._grade_job
    # Not monkeypatch: undo() would also lift conftest's guard against the real claude CLI.
    session._grade_job = lambda path, aid: None  # the grading thread was killed
    try:
        aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
        session.drain()
        session.next_step(conn, sid)
    finally:
        session._grade_job = real_job
    session._inflight.clear()  # the process restarted
    session.start(conn, replaces=sid)  # startup re-grades what was left pending
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["grade_status"] == "done" and fb["applied"]


def test_e1_grade_whose_connect_failed_is_redone(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    real_connect, opened = store.connect, []

    def locked(path=None):
        raise sqlite3.OperationalError("database is locked")

    def closed(path=None):
        c = real_connect(path)
        c.close()
        return c

    def status(aid):
        return conn.execute(
            "SELECT grade_status FROM attempts WHERE id = ?", (aid,)
        ).fetchone()[0]

    monkeypatch.setattr(
        store, "connect", locked
    )  # the grading thread can't open the database
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    assert aid not in session._inflight and status(aid) == "pending"
    # It opens, then grading and marking it failed both fail: still pending, for recover().
    monkeypatch.setattr(store, "connect", closed)
    with pytest.raises(sqlite3.ProgrammingError):
        session._grade_job(store.db_path_of(conn), aid)
    assert aid not in session._inflight and status(aid) == "pending"
    monkeypatch.setattr(
        store,
        "connect",
        lambda path=None: opened.append(real_connect(path)) or opened[-1],
    )
    session.next_step(conn, sid)
    session.start(conn, replaces=sid)  # the next session re-grades it
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["grade_status"] == "done" and fb["applied"]
    with pytest.raises(
        sqlite3.ProgrammingError, match="closed"
    ):  # the job closed its own
        opened[0].execute("SELECT 1")


def test_e2_crashed_grader_asks_for_a_manual_grade(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)

    def broken(card, answer):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(grading, "grade", broken)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["grade_status"] == "failed" and fb["needs_grade"]
    with pytest.raises(session.NeedsGrade):
        session.next_step(conn, sid)
    session.set_grade(conn, aid, "good")
    session.next_step(conn, sid)
    assert session.feedback(conn, aid)["applied"]


def test_applying_a_grade_is_all_or_nothing(conn, fake, monkeypatch):
    cid = graduate_old(conn, "Q")
    before = store.get_card(conn, cid)["fsrs_card"]
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "wrong")["attempt_id"]
    session.drain()

    def broken(*a, **kw):
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr(reading, "after_review", broken)
    with pytest.raises(sqlite3.OperationalError):
        session.next_step(conn, sid)  # fails midway through applying the review
    att = conn.execute(
        "SELECT settled, review_log_id FROM attempts WHERE id = ?", (aid,)
    ).fetchone()
    assert tuple(att) == (0, None)
    assert store.get_card(conn, cid)["fsrs_card"] == before
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'review'"
        ).fetchone()[0]
        == 0
    )
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 0
    monkeypatch.setattr(reading, "after_review", REAL_AFTER_REVIEW)
    session.next_step(conn, sid)
    assert session.feedback(conn, aid)["applied"]


REAL_AFTER_REVIEW = reading.after_review


def test_item_credit_lands_on_the_day_of_the_answer(conn, fake, monkeypatch):
    lessons.create(conn, "t")
    sid = session.start(conn)
    while step := session.next_step(conn, sid):
        if step["kind"] != "question":
            continue
        card = store.get_card(conn, step["card_id"])
        session.submit(conn, sid, step["step_id"], right(card))
        session.drain()
        if (
            step["final_block"]
            and not conn.execute(
                "SELECT 1 FROM steps WHERE lesson_id IS NOT NULL AND served_at IS NULL"
            ).fetchone()
        ):
            break  # answered the last question, closed the app before moving on
    answered = store.today(conn).isoformat()
    real_now = store.now
    monkeypatch.setattr(store, "now", lambda: real_now() + timedelta(days=1))
    monkeypatch.setattr(session, "BUDGET_START", 15)  # tomorrow has room
    session.recover(conn, stale_after=timedelta(0))  # reopened the next day
    assert completed_days(conn) == [answered] * 3


def test_override_from_history_recredits_the_original_day(conn, fake, monkeypatch):
    lessons.create(conn, "t")
    attempts = run(conn, session.start(conn))
    answered = store.today(conn).isoformat()
    real_now = store.now
    monkeypatch.setattr(store, "now", lambda: real_now() + timedelta(days=2))
    session.set_grade(conn, attempts[0], "again")
    session.set_grade(conn, attempts[0], "good")
    assert completed_days(conn) == [answered] * 3


def completed_days(conn):
    """The local day each completed lesson item is dated."""
    return [
        store.local_day(datetime.fromisoformat(r[0]), conn).isoformat()
        for r in conn.execute(
            "SELECT completed_at FROM items WHERE completed_at IS NOT NULL ORDER BY id"
        )
    ]


def test_a_second_session_leaves_a_live_one_alone(conn, fake):
    for q in ("Q1", "Q2"):
        graduate_old(conn, q)
    phone = session.start(conn)
    shown = session.next_step(conn, phone)
    laptop = session.start(conn)
    other = session.next_step(conn, laptop)
    assert other["card_id"] != shown["card_id"]  # never the card the phone is showing
    assert session.submit(conn, phone, shown["step_id"], "the right idea")["attempt_id"]
    session.drain()
    session.next_step(conn, phone)
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'review' AND card_id = ?",
            (shown["card_id"],),
        ).fetchone()[0]
        == 1
    )


def test_an_idle_session_is_reclaimed(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    phone = session.start(conn)
    shown = session.next_step(conn, phone)
    assert (
        session.next_step(conn, session.start(conn)) is None
    )  # the only card is on the phone
    real_now = store.now
    monkeypatch.setattr(
        store, "now", lambda: real_now() + session.STALE_AFTER + timedelta(1)
    )
    later = session.start(conn)
    assert session.next_step(conn, later)["card_id"] == shown["card_id"]


def test_cannot_move_on_while_a_grade_is_needed(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    monkeypatch.setattr(
        grading, "grade", lambda c, a: (_ for _ in ()).throw(RuntimeError("x"))
    )
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    with pytest.raises(session.NeedsGrade) as e:
        session.next_step(conn, sid)
    assert e.value.attempt_id == aid
    assert [a["attempt_id"] for a in session.needs_grade(conn)] == [aid]
    session.set_grade(conn, aid, "good")
    session.next_step(conn, sid)
    assert session.feedback(conn, aid)["applied"] and session.needs_grade(conn) == []


def test_failed_grades_are_retried_a_few_times_then_listed(conn, fake, monkeypatch):
    cid = graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    broken = True
    real = grading.grade

    def flaky(card, answer):
        if broken:
            raise RuntimeError("grader down")
        return real(card, answer)

    monkeypatch.setattr(grading, "grade", flaky)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()  # he closes the app; the attempt is moved on when the session goes idle
    for _ in range(session.MAX_GRADE_TRIES):
        session.recover(conn, stale_after=timedelta(0))
        session.drain()
    assert [a["attempt_id"] for a in session.needs_grade(conn)] == [aid]
    tries = conn.execute("SELECT grade_tries FROM attempts").fetchone()[0]
    assert tries == session.MAX_GRADE_TRIES
    broken = False
    session.set_grade(conn, aid, "good")
    assert session.feedback(conn, aid)["applied"]
    assert cid not in [c["id"] for c in store.due_cards(conn)]


def test_a_failed_grade_is_redone_when_the_grader_recovers(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    real = grading.grade
    monkeypatch.setattr(
        grading, "grade", lambda c, a: (_ for _ in ()).throw(RuntimeError("x"))
    )
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    monkeypatch.setattr(grading, "grade", real)
    session.start(conn, replaces=sid)
    session.drain()
    assert session.feedback(conn, aid)["applied"]


def test_abandoned_generation_is_marked_failed(conn, monkeypatch):
    lesson_id = lessons.begin(conn, "t")  # the CLI was killed while generating
    real_now = store.now
    monkeypatch.setattr(
        store,
        "now",
        lambda: real_now() + lessons.GENERATION_LIMIT + timedelta(minutes=1),
    )
    session.recover(conn)
    assert (
        conn.execute(
            "SELECT status FROM lessons WHERE id = ?", (lesson_id,)
        ).fetchone()[0]
        == "failed"
    )


def test_item_credit_stays_on_the_day_it_finished_when_an_earlier_answer_is_overridden(
    conn, fake, monkeypatch
):
    offset = [timedelta(0)]
    real_now = store.now
    monkeypatch.setattr(store, "now", lambda: real_now() + offset[0])
    lessons.create(conn, "t")
    sid = session.start(conn)
    first = None
    while step := session.next_step(conn, sid):
        if step["kind"] != "question":
            continue
        if step["final_block"]:
            break  # day 1 ends before the closing block
        out = session.submit(
            conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
        )
        session.drain()
        first = first or out["attempt_id"]
    session.end(conn, sid)
    offset[0] = timedelta(days=1)
    run(conn, session.start(conn))  # day 2: the closing block finishes every item
    before = completed_days(conn)
    assert len(before) == 3 and len(set(before)) == 1
    # A pass changed to another pass: graduation always uses Good, so nothing to redo.
    logs = conn.execute("SELECT count(*) FROM review_logs").fetchone()[0]
    assert "rescheduled" not in session.set_grade(conn, first, "easy")
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == logs
    assert completed_days(conn) == before
    # Again, then pass: the item finishes on its latest graduation, still day 2.
    session.set_grade(conn, first, "again")
    session.set_grade(conn, first, "good")
    assert completed_days(conn) == before


def test_grading_interrupted_every_time_ends_up_needing_a_grade(conn, fake):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    real_job = session._grade_job
    session._grade_job = lambda path, aid: (
        None
    )  # each grading thread dies with its process
    try:
        aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
        for _ in range(session.MAX_GRADE_TRIES + 1):
            session._inflight.clear()  # restarted
            session.recover(conn, stale_after=timedelta(0))
    finally:
        session._grade_job = real_job
    session._inflight.clear()
    session.recover(conn, stale_after=timedelta(0))
    session.drain()
    a = conn.execute("SELECT grade_status, grade_tries FROM attempts").fetchone()
    assert tuple(a) == ("failed", session.MAX_GRADE_TRIES)
    assert [x["attempt_id"] for x in session.needs_grade(conn)] == [aid]


def test_regrading_is_conditional_and_keeps_the_first_proposal(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    assert session.feedback(conn, aid)["proposed"] == "good"
    assert not session._spawn_grade(conn, aid)  # already graded: nothing to redo
    # A late duplicate run (e.g. raced by a restart) must not replace the proposal.
    fake.stage2 = "easy"
    session._grade_job(store.db_path_of(conn), aid)
    fb = session.feedback(conn, aid)
    assert (fb["proposed"], fb["final"]) == ("good", "good")


def test_a_pass_gets_its_rating_and_reason_in_one_call(conn, fake):
    """#50: the note GET /attempts/{id} returns, which the lesson page and the app show
    after "Graded hard.", says why the grader picked Hard, and the attempt keeps it."""
    graduate_old(conn, "Q")
    fake.stage2 = "hard"
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "the right idea")["attempt_id"]
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["proposed"] == "hard" and fb["note"] == "ok Hard, not Good: fine"
    assert len(fake.prompts) == 1
    assert (
        conn.execute("SELECT reason FROM attempts WHERE id = ?", (aid,)).fetchone()[0]
        == fb["note"]
    )


def test_picking_and_serving_share_one_write_transaction(conn, fake, monkeypatch):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    seen = []
    real = session._pick
    monkeypatch.setattr(
        session, "_pick", lambda c, s: seen.append(c.in_transaction) or real(c, s)
    )
    session.next_step(conn, sid)
    assert seen == [True]  # BEGIN IMMEDIATE before the reads, so another process waits


def test_another_live_sessions_retry_waits_its_gap(conn, fake):
    lessons.create(conn, "t")
    phone = session.start(conn)
    step = first_question(conn, phone)
    session.submit(conn, phone, step["step_id"], "wrong")
    session.drain()
    session.next_step(conn, phone)  # retry queued in the phone's session
    laptop = session.start(conn)
    served = []
    while (s := session.next_step(conn, laptop)) and len(served) < 2:
        served.append((s["kind"], s.get("card_id"), s.get("retry")))
        if s["kind"] == "question":
            session.submit(
                conn, laptop, s["step_id"], right(store.get_card(conn, s["card_id"]))
            )
            session.drain()
    assert (("question", step["card_id"], True)) not in served
    session.end(conn, phone)  # once the phone's session ends, its retry is anyone's
    ids = run(conn, laptop)
    assert store.get_card(conn, step["card_id"])["fsrs_card"] is not None and ids


def test_an_answer_to_old_wording_does_not_review_the_reset_card(conn, fake):
    cid = graduate_old(conn, "Does x += 1 add?")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    session.submit(conn, sid, step["step_id"], "the right idea")
    session.drain()
    assert store.edit_card(
        conn, cid, prompt="Does x -= 1 add?", answer="no, it subtracts"
    )
    fresh = store.get_card(conn, cid)["fsrs_card"]
    session.next_step(conn, sid)
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'review'"
        ).fetchone()[0]
        == 0
    )
    assert store.get_card(conn, cid)["fsrs_card"] == fresh
    # The new wording is asked later in the session instead.
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND card_id = ?", (cid,)
        ).fetchone()[0]
        == 1
    )


def test_a_prequestion_guess_neither_graduates_nor_retries(conn, monkeypatch):
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    pre = data["items"][1]["questions"][1]
    pre |= {"pre": True, "guess": GUESS}
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lessons.create(conn, "t")
    sid = session.start(conn)
    seen = []
    while step := session.next_step(conn, sid):
        if step["kind"] != "question":
            continue
        card = store.get_card(conn, step["card_id"])
        guess = card["prompt"] == pre["prompt"] and not seen
        assert step["guess"] == guess
        out = session.submit(
            conn, sid, step["step_id"], GUESS["options"][0] if guess else right(card)
        )
        session.drain()
        if card["prompt"] == pre["prompt"]:
            seen.append(out["attempt_id"])
    assert len(seen) == 2  # the guess, then the scored ask after its card
    session.next_step(conn, sid)
    guess, scored = (session.feedback(conn, a) for a in seen)
    assert not guess["graduated"] and scored["graduated"]
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 0
    assert (
        conn.execute("SELECT count(*) FROM cards WHERE fsrs_card IS NULL").fetchone()[0]
        == 0
    )


@pytest.mark.parametrize("make", ["pre", "lead"])
def test_a_right_guess_neither_reviews_nor_graduates(conn, monkeypatch, make):
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    item = data["items"][1]
    item["questions"][1]["guess"] = GUESS
    if make == "pre":
        item["questions"][1]["pre"] = True
    else:
        item["concept"] = "Closures"
        with conn:
            conn.execute("INSERT INTO concepts VALUES ('Closures', 'known', 'x')")
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lessons.create(conn, "t")
    guess = conn.execute(
        "SELECT * FROM steps WHERE kind = 'question' AND pos < (SELECT"
        " max(pos) FROM steps WHERE kind = 'explain') AND card_id IN"
        " (SELECT card_id FROM steps GROUP BY card_id HAVING count(*) = 2)"
    ).fetchone()
    sid = session.start(conn)
    aids = {}
    while step := session.next_step(conn, sid):
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            out = session.submit(
                conn,
                sid,
                step["step_id"],
                GUESS["answer"] if step["guess"] else right(card),
            )
            session.drain()
            aids[step["step_id"]] = out["attempt_id"]
    session.next_step(conn, sid)
    fb = session.feedback(conn, aids[guess["id"]])
    assert fb["final"] in ("good", "hard") and not fb["graduated"]
    assert not conn.execute(
        "SELECT 1 FROM review_logs WHERE attempt_id = ?", (aids[guess["id"]],)
    ).fetchone()
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE card_id = ?", (guess["card_id"],)
        ).fetchone()[0]
        == 1
    )  # the scored ask graduated it


def test_a_guess_is_a_labeled_pick_settled_without_the_grader(conn, monkeypatch):
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": GUESS}
    fake = FakeLLM(lesson=data)
    monkeypatch.setattr(lessons.llm, "ask", fake)
    lessons.create(conn, "t")
    sid = session.start(conn)
    while not (step := session.next_step(conn, sid)).get("guess"):
        if step["kind"] == "question":
            assert step["guess"] is False
            session.submit(
                conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
            )
            session.drain()
    card = store.get_card(conn, step["card_id"])
    # The free-recall card is guessed as a pick from the writer's three options.
    assert (
        card["kind"] == "free"
        and card["prompt"] == data["items"][1]["questions"][1]["prompt"]
    )
    assert (step["type"], step["options"], step["prompt"]) == (
        "mc",
        GUESS["options"],
        card["prompt"],
    )
    assert not {"answer", "reference"} & set(step)
    graded = sum(p.startswith("You grade one") for p in fake.prompts)
    out = session.submit(
        conn, sid, step["step_id"], GUESS["options"][0], CLIENT
    )  # wrong
    session.drain()
    assert sum(p.startswith("You grade one") for p in fake.prompts) == graded
    assert (out["reference"], out["explanation"]) == (GUESS["answer"], "")
    with pytest.raises(session.Answered):  # one tap: a resend is the same attempt
        session.submit(conn, sid, step["step_id"], GUESS["answer"])
    fb = session.feedback(conn, out["attempt_id"])
    assert (fb["reference"], fb["final"], fb["explanation"]) == (
        GUESS["answer"],
        "again",
        "",
    )
    following = session.next_step(conn, sid)
    assert following["kind"] == "explain"  # its teaching card
    assert conn.execute("SELECT count(*) FROM steps WHERE retry = 1").fetchone()[0] == 0
    assert not conn.execute(
        "SELECT 1 FROM review_logs WHERE attempt_id = ?", (out["attempt_id"],)
    ).fetchone()
    assert store.get_card(conn, card["id"])["fsrs_card"] is None


def test_a_right_tap_counts_despite_stray_spaces_in_the_writers_options(
    conn, monkeypatch
):
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    data["items"][1]["questions"][1] |= {
        "pre": True,
        "guess": {
            "options": [f" {o}\n" for o in GUESS["options"]],
            "answer": GUESS["answer"] + " ",
        },
    }
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lessons.create(conn, "t")
    sid = session.start(conn)
    while not (step := session.next_step(conn, sid)).get("guess"):
        if step["kind"] == "question":
            session.submit(
                conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
            )
            session.drain()
    assert step["options"] == GUESS["options"]
    out = session.submit(
        conn, sid, step["step_id"], GUESS["answer"]
    )  # as the client sends it
    assert out["reference"] == GUESS["answer"]
    assert session.feedback(conn, out["attempt_id"])["final"] == "good"


def test_an_old_guess_without_options_is_skipped(conn, monkeypatch):
    """Lessons built before guesses had options hold free-recall guesses: a question step
    on a card the lesson asks again later, right before its item's explanation card. They
    are skipped when reached, never shown; everything else is served as before."""
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": GUESS}
    data["items"][2]["questions"][0]["guess"] = GUESS
    data["items"][2]["concept"] = "Closures"
    with conn:
        conn.execute("INSERT INTO concepts VALUES ('Closures', 'known', 'x')")
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lesson_id = lessons.create(conn, "t")
    with conn:  # shaped like the live rows: no options in the body
        conn.execute("UPDATE steps SET body = '' WHERE kind = 'question'")
    old = [
        r[0]
        for r in conn.execute(
            "SELECT s.id FROM steps s WHERE s.lesson_id = ? AND EXISTS (SELECT 1 FROM steps t"
            " WHERE t.lesson_id = s.lesson_id AND t.card_id = s.card_id AND t.pos > s.pos)"
            " ORDER BY s.pos",
            (lesson_id,),
        )
    ]
    assert len(old) == 2  # the prequestion and the problem-first lead
    total = conn.execute(
        "SELECT count(*) FROM steps WHERE lesson_id = ?", (lesson_id,)
    ).fetchone()[0]
    sid = session.start(conn)
    served = []
    while step := session.next_step(conn, sid):
        served.append(step["step_id"])
        if step["kind"] == "question":
            assert not step["guess"]
            session.submit(
                conn, sid, step["step_id"], right(store.get_card(conn, step["card_id"]))
            )
            session.drain()
    assert not set(old) & set(served) and len(served) == total - 2
    assert (
        conn.execute(
            f"SELECT count(*) FROM steps WHERE id IN ({old[0]}, {old[1]}) AND"
            " done_at IS NOT NULL"
        ).fetchone()[0]
        == 2
    )
    assert not conn.execute(
        f"SELECT 1 FROM attempts WHERE step_id IN ({old[0]}, {old[1]})"
    ).fetchone()
    assert session.opens(conn, lesson_id) is None  # nothing left: the lesson finished
    assert (
        conn.execute("SELECT count(*) FROM cards WHERE fsrs_card IS NULL").fetchone()[0]
        == 0
    )


def test_a_guessed_card_counts_once_in_the_budget_forecast(conn, monkeypatch):
    from conftest import FakeLLM, lesson_json

    data = lesson_json()
    data["items"][1]["questions"][1] |= {"pre": True, "guess": GUESS}
    monkeypatch.setattr(lessons.llm, "ask", FakeLLM(lesson=data))
    lid = lessons.create(conn, "t")
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE kind = 'question' AND lesson_id"
            " IS NOT NULL"
        ).fetchone()[0]
        == 7
    )
    assert session._new_cards(conn, lid) == 6


def test_a_retry_queued_after_the_session_ended_is_still_offered(conn, monkeypatch):
    """He answers the last question wrong and moves on while it is graded: the Again lands
    after the session is done. Today must still offer the retry, and the session serves it."""
    lid = lessons.begin(conn, "t")
    iid = conn.execute(
        "INSERT INTO items (lesson_id, idx, title, kind) VALUES (?,0,'I','fact')",
        (lid,),
    ).lastrowid
    cid = store.add_card(conn, "Q?", "A", "lesson", idea_units=["u"], item_id=iid)
    conn.execute(
        "INSERT INTO steps (lesson_id, pos, kind, card_id, item_id, final_block)"
        " VALUES (?,0,'question',?,?,1)",
        (lid, cid, iid),
    )
    conn.execute("UPDATE lessons SET status = 'ready' WHERE id = ?", (lid,))
    conn.commit()
    gate = threading.Event()

    def slow_again(card, answer):
        gate.wait(5)
        return {
            "proposed": Rating.Again,
            "reason": "wrong",
            "idea_units": [],
            "model": "m",
            "prompt_version": "v",
        }

    monkeypatch.setattr(grading, "grade", slow_again)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    session.submit(conn, sid, step["step_id"], "wrong")
    assert session.next_step(conn, sid) is None  # done, the grade still pending
    gate.set()
    session.drain()
    assert session.estimate(conn)["lesson_minutes"] > 0
    bar = session.lesson_bar(conn)
    assert bar["lesson_id"] == lid and bar["opens"] == "now"
    again = session.next_step(conn, sid)  # the done screen asks again
    assert again["card_id"] == cid and again["retry"]


def test_concurrent_answers_to_one_question_record_one_attempt(conn, monkeypatch):
    cid = store.add_card(conn, "Q", "A", "s", idea_units=["u"])
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    path, gate, out = store.db_path_of(conn), threading.Barrier(4), []
    get_card = store.get_card

    def slow_get_card(
        c, card_id
    ):  # widen the gap between "answered yet?" and the insert
        import time

        time.sleep(0.05)
        return get_card(c, card_id)

    monkeypatch.setattr(store, "get_card", slow_get_card)
    grading_was = grading.grade
    grading.grade = lambda card, answer: {
        "proposed": Rating.Good,
        "reason": "",
        "model": "m",
        "idea_units": [],
        "prompt_version": "v",
    }

    def answer():
        c = store.connect(path)
        gate.wait()
        try:
            out.append(
                session.submit(c, sid, step["step_id"], "the right idea")["attempt_id"]
            )
        except session.Answered as e:
            out.append(e.attempt_id)

    try:
        threads = [threading.Thread(target=answer) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
    finally:
        session.drain()
        grading.grade = grading_was
    assert len(set(out)) == 1
    assert conn.execute("SELECT count(*) FROM attempts").fetchone()[0] == 1


def test_concurrent_moves_from_a_reading_card_serve_one_card(conn, fake, monkeypatch):
    lessons.create(conn, "monkey patching")
    sid = session.start(conn)
    assert session.next_step(conn, sid)["kind"] == "explain"
    path, gate, out = store.db_path_of(conn), threading.Barrier(3), []
    pick = session._pick

    def slow_pick(c, s):  # keep the first move in flight while the others arrive
        import time

        time.sleep(0.1)
        return pick(c, s)

    monkeypatch.setattr(session, "_pick", slow_pick)

    def move():
        c = store.connect(path)
        gate.wait()
        out.append(session.next_step(c, sid)["step_id"])

    threads = [threading.Thread(target=move) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(out)) == 1  # all three got the same next card; none was skipped
    assert session._serial(conn, sid) == 2


SVG = '<svg xmlns="http://www.w3.org/2000/svg"><text>{}</text></svg>'


def test_a_served_step_carries_its_cards_diagram_else_its_items(conn, fake):
    """A card's own diagram on its first showing and its retry; its item's otherwise, but
    not in the final block; nothing for an item without one."""
    lesson_id = lessons.create(conn, "monkey patching")
    miss = conn.execute(
        "SELECT s.id, s.item_id FROM steps s JOIN cards c ON c.id = s.card_id"
        " WHERE s.lesson_id = ? AND c.prompt = ?",
        (lesson_id, MISS),
    ).fetchone()
    store.set_diagram(conn, "steps", miss["id"], SVG.format("own"))
    store.set_diagram(conn, "items", miss["item_id"], SVG.format("item"))
    names = {SVG.format("own"): "own", SVG.format("item"): "item", None: None}
    sid, missed, seen = session.start(conn), False, []
    while step := session.next_step(conn, sid):
        row = conn.execute(
            "SELECT * FROM steps WHERE id = ?", (step["step_id"],)
        ).fetchone()
        seen.append(
            (
                row["card_id"]
                == conn.execute(
                    "SELECT card_id FROM steps WHERE id = ?", (miss["id"],)
                ).fetchone()[0],
                row["item_id"] == miss["item_id"],
                bool(row["final_block"]),
                names.get(step.get("diagram")),
            )
        )
        if step["kind"] == "question":
            card = store.get_card(conn, step["card_id"])
            wrong = card["prompt"] == MISS and not missed
            missed |= wrong
            session.submit(
                conn, sid, step["step_id"], "wrong" if wrong else right(card)
            )
            session.drain()
    assert [d for own, _, _, d in seen if own] == [
        "own",
        "own",
    ]  # first showing and retry
    others = [(item, final, d) for own, item, final, d in seen if not own]
    assert {d for item, final, d in others if item and not final} == {"item"}
    assert {d for item, final, d in others if final or not item} == {None}
    assert any(final for _, final, _ in others)
    # A final-block card asked again (a retry has no final_block of its own) stays bare.
    final = conn.execute(
        "SELECT card_id, item_id FROM steps WHERE lesson_id = ? AND"
        " final_block = 1 AND id != ?",
        (lesson_id, miss["id"]),
    ).fetchone()
    store.set_diagram(conn, "items", final["item_id"], SVG.format("item"))
    retry = conn.execute(
        "INSERT INTO steps (kind, card_id, item_id, retry) VALUES"
        " ('question', ?, ?, 1) RETURNING *",
        tuple(final),
    ).fetchone()
    assert session.step_diagram(conn, retry) is None


# ---------- #61: a follow-up when a close answer seems to imply a missing unit ----------

TREE = (
    "Why does a type -> item ID -> setting folder tree fight you when you want peak value"
    " for every item at one setting?"
)
TREE_UNITS = ["the tree fixes one grouping order", "other groupings need a full walk"]
CLOSE = "close: you walk each directory, collect the data at the bottom, and regroup it"


def close_answer(conn, units=TREE_UNITS):
    """A due review answered close (the fake marks the first unit missing). Returns
    (session, attempt id, card id)."""
    cid = store.add_card(
        conn, TREE, "The tree fixes one grouping order.", repr(units), idea_units=units
    )
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], CLOSE)["attempt_id"]
    session.drain()
    return sid, aid, cid


def review_rating(conn, cid):
    return conn.execute(
        "SELECT rating FROM review_logs WHERE card_id = ? AND origin = 'review'", (cid,)
    ).fetchone()[0]


def test_a_right_follow_up_counts_the_unit_it_tests(conn, fake):
    sid, aid, cid = close_answer(conn)
    fb = session.feedback(conn, aid)
    assert fb["proposed"] == "hard" and fb["probe"] == {
        "question": fake.probe,
        "answer": None,
        "status": "open",
    }
    assert len(fake.prompts) == 1
    assert all(f"- {unit}" in fake.prompts[0] for unit in TREE_UNITS)
    assert (
        conn.execute(
            "SELECT json_extract(probe, '$.unit') FROM attempts WHERE id = ?", (aid,)
        ).fetchone()[0]
        == TREE_UNITS[0]
    )
    assert session.answer_probe(conn, aid, "right: easy, it groups by type")["probe"][
        "status"
    ] in ("checking", "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "right" and fb["proposed"] == fb["final"] == "good"
    assert all(u["present"] for u in fb["idea_units"]) and TREE_UNITS[0] in fb["note"]
    with pytest.raises(
        LookupError, match="already has an answer"
    ):  # one follow-up, once
        session.answer_probe(conn, aid, "right again")
    assert session.next_step(conn, sid) is None
    assert (
        session.feedback(conn, aid)["applied"]
        and review_rating(conn, cid) == Rating.Good
    )


def test_a_right_follow_up_with_another_unit_still_missing_stays_hard(conn, fake):
    _, aid, _ = close_answer(conn, TREE_UNITS + ["a third idea"])
    with conn:  # the grader marked the third missing too
        conn.execute(
            "UPDATE attempts SET idea_units = ? WHERE id = ?",
            (
                json.dumps(
                    [{"unit": u, "present": False} for u in TREE_UNITS[:1]]
                    + [
                        {"unit": TREE_UNITS[1], "present": True},
                        {"unit": "a third idea", "present": False},
                    ]
                ),
                aid,
            ),
        )
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "right" and fb["final"] == "hard"
    assert [u["present"] for u in fb["idea_units"]] == [True, True, False]
    assert "2 of 3 ideas; still missing: a third idea." in fb["note"]


def test_a_wrong_follow_up_leaves_the_unit_missing(conn, fake):
    sid, aid, cid = close_answer(conn)
    session.answer_probe(conn, aid, "hard, you'd have to walk it all")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "wrong" and fb["proposed"] == fb["final"] == "hard"
    assert [u["present"] for u in fb["idea_units"]] == [False, True]
    assert f'didn\'t show "{TREE_UNITS[0]}"' in fb["note"]
    assert (
        session.next_step(conn, sid) is None and review_rating(conn, cid) == Rating.Hard
    )


def test_a_clearly_wrong_answer_or_one_implying_nothing_gets_no_follow_up(conn, fake):
    graduate_old(conn, "Q")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "no idea really")["attempt_id"]
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["proposed"] == "again" and fb["probe"] is None
    assert len(fake.prompts) == 1
    with pytest.raises(LookupError, match="no follow-up"):
        session.answer_probe(conn, aid, "right")
    fake.probe = None  # close, but the model finds no missing unit implied
    _, aid, _ = close_answer(conn)
    assert session.feedback(conn, aid)["probe"] is None
    assert session.feedback(conn, aid)["proposed"] == "hard"


def test_a_follow_up_left_unanswered_closes_and_the_grade_stands(conn, fake):
    """The iPhone app never answers one: moving on applies the grade proposed with the
    unit missing, and a late reply is refused."""
    sid, aid, cid = close_answer(conn)
    assert session.next_step(conn, sid) is None
    fb = session.feedback(conn, aid)
    assert (
        fb["applied"] and fb["final"] == "hard" and fb["probe"]["status"] == "skipped"
    )
    assert review_rating(conn, cid) == Rating.Hard
    with pytest.raises(LookupError, match="closed"):
        session.answer_probe(conn, aid, "right")
    # A tab closed mid follow-up: recovery moves the attempt on, the same way.
    session.end(conn, sid)
    _, aid, _ = close_answer(conn, ["x", "y"])
    session.recover(conn, stale_after=timedelta(0))
    fb = session.feedback(conn, aid)
    assert (
        fb["applied"] and fb["final"] == "hard" and fb["probe"]["status"] == "skipped"
    )


def test_the_grade_waits_for_a_follow_up_being_checked(conn, fake, monkeypatch):
    """Moving on while the reply is checked: the grade applies once the check is in, with
    its result. A check lost to a restart is done again."""
    sid, aid, cid = close_answer(conn)
    gate, real = threading.Event(), grading.check_probe

    def slow(card, p, reply):
        gate.wait(5)
        return real(card, p, reply)

    monkeypatch.setattr(grading, "check_probe", slow)
    session.answer_probe(conn, aid, "right")
    assert session.next_step(conn, sid) is None
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "checking" and not fb["applied"]
    gate.set()
    session.drain()
    fb = session.feedback(conn, aid)
    assert (
        fb["applied"]
        and fb["final"] == "good"
        and review_rating(conn, cid) == Rating.Good
    )

    _, aid, _ = close_answer(conn, ["x", "y"])
    with conn:  # the reply recorded, and the process gone before its check
        conn.execute("UPDATE attempts SET probe_answer = 'right' WHERE id = ?", (aid,))
    session.recover(conn, stale_after=timedelta(0))
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "right" and fb["applied"] and fb["final"] == "good"


def test_a_follow_up_that_cant_be_checked_leaves_the_grade(conn, fake, monkeypatch):
    _, aid, _ = close_answer(conn)

    def down(card, p, reply):
        raise RuntimeError("grader down")

    monkeypatch.setattr(grading, "check_probe", down)
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "failed" and fb["final"] == "hard"
    assert "couldn't be checked" in fb["note"]
    with pytest.raises(ValueError):
        session.answer_probe(conn, aid, " ")


def test_a_check_whose_write_fails_closes_as_failed_not_stuck(conn, fake, monkeypatch):
    """#64 review: a locked write must not leave the card on "checking" until a restart."""
    sid, aid, _ = close_answer(conn)
    real, calls = session._record_probe, []

    def locked_once(conn, aid, result, card=None):
        calls.append(result)
        if len(calls) == 1:
            raise sqlite3.OperationalError("database is locked")
        return real(conn, aid, result, card)

    monkeypatch.setattr(session, "_record_probe", locked_once)
    session.answer_probe(conn, aid, "right")
    session.drain()
    assert calls == ["right", "failed"]
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "failed" and fb["final"] == "hard"
    assert (
        session.next_step(conn, sid) is None and session.feedback(conn, aid)["applied"]
    )


def test_picking_the_current_grade_during_a_follow_up_keeps_it(conn, fake):
    _, aid, _ = close_answer(conn)
    session.set_grade(conn, aid, "hard")
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "right" and fb["final"] == "hard"


def test_a_new_card_with_a_right_follow_up_graduates(conn, fake):
    """A follow-up comes only without a second reading, so a card not yet scheduled that
    it lifts is a plain pass: it graduates, with no same-session retry."""
    lessons.create(conn, "t")
    sid = session.start(conn)
    step = first_question(conn, sid)
    cid = step["card_id"]
    assert store.get_card(conn, cid)["kind"] == "free"
    aid = session.submit(conn, sid, step["step_id"], CLOSE)["attempt_id"]
    session.drain()
    assert session.feedback(conn, aid)["probe"]["status"] == "open"
    session.answer_probe(conn, aid, "right: easy, it groups by type")
    session.drain()
    session.next_step(conn, sid)
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == "right" and fb["applied"] and fb["graduated"]
    att = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    assert att["other_reading"] is None and att["retry_step_id"] is None
