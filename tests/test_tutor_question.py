"""Optional practice is distinct from grading a close answer."""

from datetime import timedelta

import pytest
from fsrs import Rating

from learn import api, jev, lessons, llm, session, store

PROMPT = "How does a stack work?"
UNIT = "last in, first out"
EXAMPLE = "You push A then B onto a stack. Which comes off first, and why?"
MISS = {
    "verdict": "fail",
    "idea_units": [{"unit": UNIT, "present": False}],
    "note": "A stack removes the newest item first.",
    "tutor_question": EXAMPLE,
}


def review(conn, kind="free"):
    cid = store.add_card(conn, PROMPT, UNIT, "test", kind=kind, idea_units=[UNIT])
    store.record_review(conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10))
    return session.start(conn), cid


def answer(conn, sid):
    step = session.next_step(conn, sid)["step_id"]
    aid = session.submit(conn, sid, step, "first in, first out")["attempt_id"]
    session.drain()
    return step, session.feedback(conn, aid)


def test_example_is_free_to_skip_and_reply_cannot_regrade(conn, monkeypatch):
    calls = []

    def ask(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return MISS, "model"
        return {"explanation": "B was added last."}, "model"

    monkeypatch.setattr(llm, "ask", ask)
    sid, cid = review(conn)
    step, fb = answer(conn, sid)
    assert fb["tutor_question"] == EXAMPLE and fb["note"] == MISS["note"]
    assert len(calls) == 1 and '"tutor_question"' in calls[0]
    assert not conn.execute("SELECT * FROM rewrite_flags").fetchall()
    due = store.get_card(conn, cid)["due"]
    with store.connect() as reopened:
        assert session.feedback(reopened, fb["attempt_id"]) == fb
        _, sections = lessons.confused(
            reopened, step, question="B because it went on top."
        )
        assert sections[0]["text"] == "B was added last."
        assert EXAMPLE in calls[1] and "B because it went on top." in calls[1]
        assert session.feedback(reopened, fb["attempt_id"]) == fb
        assert store.get_card(reopened, cid)["due"] == due
        assert session.next_step(reopened, sid)["retry"]
        assert len(calls) == 2
        assert session.feedback(reopened, fb["attempt_id"])["final"] == "again"


@pytest.mark.parametrize("knows", [True, False])
def test_wait_for_scored_follow_up(conn, monkeypatch, knows):
    probe = {"unit": UNIT, "question": "Which end?", "expects": "top"}
    reply = dict(MISS, verdict="close", probe=probe)
    monkeypatch.setattr(llm, "ask", lambda _: (reply, "model"))
    sid, _ = review(conn)
    _, fb = answer(conn, sid)
    assert fb["probe"]["status"] == "open" and fb["tutor_question"] is None
    monkeypatch.setattr(llm, "ask", lambda _: ({"knows": knows}, "model"))
    session.answer_probe(conn, fb["attempt_id"], "top" if knows else "bottom")
    session.drain()
    done = session.feedback(conn, fb["attempt_id"])
    assert done["tutor_question"] == (None if knows else EXAMPLE)


@pytest.mark.parametrize(
    "changes",
    [
        {"tutor_question": ["Why?"]},
        {"tutor_question": PROMPT},
        {"tutor_question": "What? Why?"},
        {"has_other_reading": True, "other_reading": "The wording allows either."},
        {
            "verdict": "pass",
            "grade": "hard",
            "idea_units": [{"unit": UNIT, "present": True}],
        },
        {"verdict": "unknown"},
    ],
)
def test_no_misleading_practice(conn, monkeypatch, changes):
    monkeypatch.setattr(llm, "ask", lambda _: (MISS | changes, "model"))
    sid, _ = review(conn)
    _, fb = answer(conn, sid)
    assert fb["tutor_question"] is None


def test_second_miss_offers_practice_until_overridden(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda _: ({"same": False}, "model"))
    sid, _ = review(conn, "exact")
    _, first = answer(conn, sid)
    assert first["final"] == "again" and first["tutor_question"] is None
    _, second = answer(conn, sid)
    assert second["tutor_question"].endswith("?")
    assert (
        session.set_grade(conn, second["attempt_id"], "good")["tutor_question"] is None
    )


def test_dont_know_on_retry_and_recover_a_lost_tutor_response(conn, fake):
    sid, _ = review(conn)
    _, first = answer(conn, sid)
    assert first["final"] == "again" and not first["tutor_question"]
    step = session.next_step(conn, sid)["step_id"]
    _, out = api.post_confusing(conn, {"reason": "unknown"}, step)
    aid = out["submitted"]["attempt_id"]
    fb = session.feedback(conn, aid)
    assert fb["final"] == "again" and fb["tutor_question"]
    reply = {"question": "The last one goes first.", "practice": True}
    result = api.post_confusing(conn, reply, step)
    calls = len(fake.prompts)
    assert api.post_confusing(conn, reply, step) == result
    assert len(fake.prompts) == calls
    reply["question"] = "The top plate goes first."
    assert api.post_confusing(conn, reply, step) != result
    assert len(fake.prompts) == calls + 1
    assert session.feedback(conn, aid) == fb
    assert session.next_step(conn, sid)["retry"]


def test_classifier_contradiction_needs_no_second_grading_call(conn, monkeypatch):
    proposal = {
        "model": jev.MODEL,
        "prompt_version": "jev-v1",
        "proposed": Rating.Again,
        "reason": MISS["note"],
        "idea_units": MISS["idea_units"],
    }
    monkeypatch.setattr(jev, "grade", lambda *_: proposal)
    sid, _ = review(conn)
    _, fb = answer(conn, sid)
    assert fb["final"] == "again" and "explanation" in fb["tutor_question"]


def test_new_card_version_gets_a_fresh_start(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda _: ({"same": False}, "model"))
    sid, cid = review(conn, "exact")
    _, first = answer(conn, sid)
    store.edit_card(conn, cid, explanation="Think of a pile of plates.")
    _, second = answer(conn, sid)
    assert first["final"] == second["final"] == "again"
    assert not second["tutor_question"]


def test_migrate_old_answers_without_backfilling_examples(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda _: (MISS, "model"))
    sid, _ = review(conn)
    _, fb = answer(conn, sid)
    with conn:
        conn.execute("ALTER TABLE attempts DROP COLUMN tutor_question")
    with store.connect() as reopened:
        assert session.feedback(reopened, fb["attempt_id"]) == dict(
            fb, tutor_question=None
        )
