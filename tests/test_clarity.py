from datetime import datetime, timedelta

import pytest
from fsrs import Rating

from learn import grading, llm, session, store

QUESTION = "How does a cache save time?"
REFERENCE = "A cache avoids recomputing a result by storing it for later use."
GIVEN = "It is faster because the result, it already has it from last time."
CLARITY = {
    "rewrite": "The cache saves time by reusing the previous result.",
    "tip": "Naming the cache makes it clear what 'it' means.",
}
UNIT = "uses a saved result"
PASS = {
    "idea_units": [{"unit": UNIT, "present": True}],
    "verdict": "pass",
    "grade": "good",
    "clarity": CLARITY,
}


def scheduled(conn):
    cid = store.add_card(conn, QUESTION, REFERENCE, "test", idea_units=[UNIT])
    store.record_review(conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10))
    return cid


def submit(conn):
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], GIVEN)["attempt_id"]
    session.drain()
    return sid, aid


def test_rewrite_survives_reopen_and_repeat_without_another_call(conn, monkeypatch):
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        return PASS, "model"

    monkeypatch.setattr(llm, "ask", ask)
    cid = scheduled(conn)
    sid, aid = submit(conn)
    assert session.next_step(conn, sid) is None
    with store.connect() as reopened:
        feedback = session.feedback(reopened, aid)
        assert feedback["clarity"] == CLARITY
        assert feedback["answer"] == GIVEN and feedback["reference"] == REFERENCE
        assert feedback["note"] == "" and feedback["final"] == "good"
        due = datetime.fromisoformat(store.get_card(reopened, cid)["due"])
        monkeypatch.setattr(store, "now", lambda: due + timedelta(days=1))
        _, repeat = submit(reopened)
        assert session.feedback(reopened, repeat)["clarity"] == CLARITY
    assert len(prompts) == 1
    assert GIVEN in prompts[0] and '"clarity"' in prompts[0]


@pytest.mark.parametrize(
    "bad",
    [
        None,
        "rewrite",
        {"tip": "Name it."},
        dict(CLARITY, rewrite=1),
        dict(CLARITY, rewrite=GIVEN.upper()),
        dict(CLARITY, rewrite=REFERENCE),
        dict(CLARITY, tip=" "),
        dict(CLARITY, rewrite="—"),
        dict(CLARITY, tip="..."),
        dict(CLARITY, tip="x" * 141),
    ],
)
def test_unusable_suggestion_does_not_change_grade(conn, monkeypatch, bad):
    card = store.get_card(conn, scheduled(conn))
    monkeypatch.setattr(llm, "ask", lambda _: (dict(PASS, clarity=bad), "model"))
    result = grading.grade(card, GIVEN)
    assert result["proposed"] == Rating.Good and not result.get("clarity")


@pytest.mark.parametrize(
    "changes",
    [
        {"verdict": "fail"},
        {
            "verdict": "unclear",
            "has_other_reading": True,
            "other_reading": "a different use",
        },
    ],
)
def test_no_rewrite_for_wrong_or_ambiguous_answers(conn, monkeypatch, changes):
    card = store.get_card(conn, scheduled(conn))
    monkeypatch.setattr(llm, "ask", lambda _: (PASS | changes, "model"))
    assert not grading.grade(card, GIVEN).get("clarity")


def test_follow_up_hides_rewording_until_resolved(conn, monkeypatch):
    scheduled(conn)
    reply = dict(
        PASS,
        verdict="unclear",
        idea_units=[{"unit": UNIT, "present": False}],
        probe={
            "unit": UNIT,
            "question": "What does the cache do with that result?",
            "expects": "reuse it",
        },
    )
    monkeypatch.setattr(llm, "ask", lambda _: (reply, "model"))
    _, aid = submit(conn)
    feedback = session.feedback(conn, aid)
    assert feedback["probe"]["status"] == "open" and not feedback["clarity"]
    monkeypatch.setattr(
        llm, "ask", lambda _: ({"knows": True, "reason": "Yes."}, "model")
    )
    session.answer_probe(conn, aid, "reuse it")
    session.drain()
    feedback = session.feedback(conn, aid)
    assert feedback["probe"]["status"] == "right" and feedback["clarity"] == CLARITY


def test_existing_attempt_without_clarity_migrates(conn, monkeypatch):
    scheduled(conn)
    monkeypatch.setattr(llm, "ask", lambda _: (PASS, "model"))
    _, aid = submit(conn)
    with conn:
        conn.execute("ALTER TABLE attempts DROP COLUMN clarity")
    with store.connect() as reopened:
        feedback = session.feedback(reopened, aid)
        assert feedback["answer"] == GIVEN and feedback["clarity"] is None
