"""Response time distinguishes two passing ratings on scheduled reviews."""

from datetime import datetime, timedelta

import pytest
from fsrs import Rating

from learn import session, store

QUICK = {
    "input_mode": "typed",
    "rendered_at": 10,
    "first_input_at": 13,
    "recall_end_at": 25,
    "submitted_at": 25,
}


def due_card(conn, **kwargs):
    cid = store.add_card(conn, "Q", "right", "s", idea_units=["u"], **kwargs)
    store.record_review(
        conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10), origin="lesson"
    )
    return cid


def review(conn, client, answer="right"):
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], answer, client)["attempt_id"]
    session.drain()
    return sid, aid


@pytest.mark.parametrize(
    "signals, expected",
    [
        ({}, Rating.Easy),
        ({"input_mode": "keyboard", "first_input_at": 13.01}, Rating.Good),
        ({"submitted_at": 70, "recall_end_at": 70}, Rating.Good),
        ({"input_mode": "voice", "submitted_at": 70}, Rating.Easy),
        ({"input_mode": "whisper", "submitted_at": 70}, Rating.Easy),
    ],
)
def test_time_to_answer_counts_before_processing(conn, fake, signals, expected):
    due_card(conn)
    sid, aid = review(conn, QUICK | signals)
    fb = session.feedback(conn, aid)
    assert fb["proposed"] == fb["final"] == expected.name.lower()
    assert fb["note"] == ""
    assert session.next_step(conn, sid) is None
    assert (
        conn.execute(
            "SELECT rating FROM review_logs WHERE attempt_id = ?", (aid,)
        ).fetchone()[0]
        == expected
    )


@pytest.mark.parametrize(
    "signals",
    [
        {"hints": 1},
        {"revealed_at": 11},
        {"events": [{"phase": "background", "at": 11}]},
        {"input_mode": "tap"},
        {"submitted_at": 70},  # typed answer cannot finish early
        {"first_input_at": None},
        {"first_input_at": 9},
        {"first_input_at": "11"},
        {
            "rendered_at": True,
            "first_input_at": 3,
            "submitted_at": 5,
            "recall_end_at": 5,
        },
        {"rendered_at": -1, "first_input_at": 1, "submitted_at": 5, "recall_end_at": 5},
        {"recall_end_at": 12, "submitted_at": 12},
        {"input_mode": "voice", "submitted_at": 24},
        {"input_mode": "voice", "submitted_at": float("inf")},
        {"recall_end_at": float("nan")},
    ],
)
def test_easily_worded_pass_still_needs_clear_timing(conn, fake, signals):
    due_card(conn)
    fake.stage2 = "easy"
    _, aid = review(conn, QUICK | signals)
    fb = session.feedback(conn, aid)
    assert fb["final"] == "good" and fb["note"] == ""


def test_legacy_client_keeps_model_rating(conn, fake):
    due_card(conn)
    fake.stage2 = "easy"
    _, aid = review(conn, {"rendered_at": 0, "submitted_at": 60})
    assert session.feedback(conn, aid)["final"] == "easy"


def test_exact_match_can_be_easy(conn, fake):
    due_card(conn, kind="exact")
    _, aid = review(conn, QUICK)
    assert session.feedback(conn, aid)["final"] == "easy"
    assert fake.prompts == []


def test_fast_choice_is_still_recognition(conn, fake):
    due_card(conn, kind="mc", options=["right", "wrong"])
    _, aid = review(conn, QUICK)
    assert session.feedback(conn, aid)["final"] == "hard"


def test_close_answer_and_follow_up_keep_their_own_grades(conn, fake):
    due_card(conn)
    _, aid = review(conn, QUICK, "close")
    assert session.feedback(conn, aid)["final"] == "hard"
    session.answer_probe(conn, aid, "right")
    session.drain()
    assert session.feedback(conn, aid)["final"] == "good"


def test_miss_and_retry_do_not_become_easy(conn, fake):
    due_card(conn)
    sid, aid = review(conn, QUICK, "wrong")
    assert session.feedback(conn, aid)["final"] == "again"
    retry = session.next_step(conn, sid)
    assert retry["retry"]
    attempt = session.submit(conn, sid, retry["step_id"], "right", QUICK)
    session.drain()
    assert session.feedback(conn, attempt["attempt_id"])["final"] == "good"


@pytest.mark.parametrize(
    "original, second, expected, calls",
    [
        ("good", QUICK | {"first_input_at": 19}, "good", 1),
        ("good", {}, "good", 1),
        ("easy", {}, "easy", 2),
    ],
)
def test_timing_does_not_change_what_can_be_reused(
    conn, fake, monkeypatch, original, second, expected, calls
):
    fake.stage2 = original
    cid = due_card(conn)
    first = QUICK if original == "good" else QUICK | {"first_input_at": 19}
    sid, aid = review(conn, first)
    assert session.feedback(conn, aid)["final"] != original
    assert session.next_step(conn, sid) is None
    due = datetime.fromisoformat(store.get_card(conn, cid)["due"])
    monkeypatch.setattr(store, "now", lambda: due + timedelta(days=1))
    _, aid = review(conn, second)
    assert session.feedback(conn, aid)["final"] == expected
    assert len(fake.prompts) == calls


def test_cached_pass_uses_current_speed_and_respects_override(conn, fake, monkeypatch):
    cid = due_card(conn)
    sid, _ = review(conn, QUICK | {"first_input_at": 22})
    assert session.next_step(conn, sid) is None
    due = datetime.fromisoformat(store.get_card(conn, cid)["due"])
    monkeypatch.setattr(store, "now", lambda: due + timedelta(days=1))
    sid, aid = review(conn, QUICK)
    assert len(fake.prompts) == 1
    assert session.feedback(conn, aid)["final"] == "easy"
    session.set_grade(conn, aid, "hard")
    assert session.next_step(conn, sid) is None
    assert tuple(
        conn.execute(
            "SELECT proposed_rating, rating FROM review_logs WHERE attempt_id = ?",
            (aid,),
        ).fetchone()
    ) == (Rating.Easy, Rating.Hard)
