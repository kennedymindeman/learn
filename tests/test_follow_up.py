"""An unclear answer gets one follow-up, and its reply decides pass or fail (#159)."""

import pytest
from fsrs import Rating
from test_session import CLOSE, TREE, TREE_UNITS, close_answer, review_rating

from learn import grading, llm, session, store


@pytest.mark.parametrize(
    "reply, knows, status, rating",
    [
        ("easy, type is always first", True, "right", Rating.Good),
        ("maybe", False, "wrong", Rating.Again),
        ("easy", "yes", "failed", Rating.Good),  # a malformed check isn't his fault
    ],
)
@pytest.mark.parametrize("extra", [[], ["another idea the answer left out"]])
def test_the_reply_decides_pass_or_fail(
    conn, fake, monkeypatch, reply, knows, status, rating, extra
):
    units = TREE_UNITS + extra

    def ask(prompt):
        result, model = fake(prompt)
        if "idea_units" in result:
            for mark in result["idea_units"][2:]:
                mark["present"] = False
        else:
            result["knows"] = knows
        return result, model

    monkeypatch.setattr(llm, "ask", ask)
    sid, aid, cid = close_answer(conn, units)
    session.answer_probe(conn, aid, reply)
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == status
    assert fb["proposed"] == fb["final"] == rating.name.lower()
    assert fb["result"] == ("incorrect" if rating == Rating.Again else "correct")
    assert fb["idea_units"][0]["present"] == (status == "right")
    retry = session.next_step(conn, sid)
    assert bool(retry and retry["retry"]) == (rating == Rating.Again)
    assert review_rating(conn, cid) == rating
    _, check = fake.prompts
    assert all(
        text in check for text in [TREE, CLOSE, fake.probe, reply, TREE_UNITS[0]]
    )


def test_no_result_shows_while_a_follow_up_is_undecided(conn, fake, monkeypatch):
    sid, aid, cid = close_answer(conn)
    fb = session.feedback(conn, aid)
    assert (fb["probe"]["status"], fb["result"]) == ("open", None)
    # The grade if he skips it, which iPhone build 300 shows as soon as he does.
    assert fb["final"] == "again"
    monkeypatch.setattr(session, "_spawn_probe", lambda conn, aid: None)
    fb = session.answer_probe(conn, aid, "right")
    assert (fb["probe"]["status"], fb["result"]) == ("checking", None)


@pytest.mark.parametrize("answered", [False, True])
@pytest.mark.parametrize("grade, result", [("good", "correct"), ("again", "incorrect")])
def test_his_own_grade_settles_a_follow_up(
    conn, fake, monkeypatch, answered, grade, result
):
    """It stands over a check still running, and the card is scheduled once."""
    sid, aid, cid = close_answer(conn)
    if answered:
        monkeypatch.setattr(session, "_spawn_probe", lambda conn, aid: None)
        session.answer_probe(conn, aid, "maybe" if grade == "good" else "right")
    fb = session.set_grade(conn, aid, grade)
    assert (fb["final"], fb["result"]) == (grade, result)
    assert fb["probe"]["status"] == ("checking" if answered else "skipped")
    with pytest.raises(LookupError):
        session.answer_probe(conn, aid, "a late reply")
    session.next_step(conn, sid)
    if answered:
        session._probe_job(store.db_path_of(conn), aid)
        session._probe_job(store.db_path_of(conn), aid)
    fb = session.feedback(conn, aid)
    assert (fb["final"], fb["result"], fb["applied"]) == (grade, result, True)
    assert [
        r[0]
        for r in conn.execute(
            "SELECT rating FROM review_logs WHERE attempt_id = ?", (aid,)
        )
    ] == [session.GRADES[grade]]
    assert conn.execute(
        "SELECT count(*) FROM steps WHERE retry = 1 AND card_id = ?", (cid,)
    ).fetchone()[0] == (grade == "again")


def test_moving_on_before_an_unclear_grade_lands_brings_the_card_back(
    conn, fake, monkeypatch
):
    """He never saw the follow-up, so nothing shows he knows it."""
    spawned = []
    monkeypatch.setattr(session, "_spawn_grade", lambda conn, aid: spawned.append(aid))
    sid, aid, cid = close_answer(conn)
    assert session.next_step(conn, sid) is None  # nothing left while it is graded
    session._grade_job(store.db_path_of(conn), aid)
    fb = session.feedback(conn, aid)
    assert (fb["probe"]["status"], fb["result"], fb["applied"]) == (
        "skipped",
        "incorrect",
        True,
    )
    assert session.next_step(conn, sid)["retry"]


@pytest.mark.parametrize(
    "probe",
    [
        None,
        "What else?",
        {"unit": TREE_UNITS[0], "question": " "},
        {"unit": "an idea the card doesn't list", "question": "What else?"},
        {"unit": TREE_UNITS[1], "question": "Which one did he already give?"},
    ],
)
def test_an_unclear_answer_without_a_usable_follow_up_passes(
    conn, fake, monkeypatch, probe
):
    def ask(prompt):
        result, model = fake(prompt)
        return result | {"probe": probe}, model

    monkeypatch.setattr(llm, "ask", ask)
    sid, aid, cid = close_answer(conn)
    fb = session.feedback(conn, aid)
    assert (fb["probe"], fb["final"], fb["result"]) == (None, "good", "correct")
    assert session.next_step(conn, sid) is None
    assert review_rating(conn, cid) == Rating.Good


def test_follow_up_ignores_an_edit_to_the_requirements(conn, fake):
    _, aid, cid = close_answer(conn)
    store.edit_card(conn, cid, idea_units=["new requirement"])
    session.answer_probe(conn, aid, "right")
    session.drain()
    assert session.feedback(conn, aid)["final"] == "good"
    assert "new requirement" not in fake.prompts[-1]


def test_a_practice_round_has_no_follow_up_to_ask(fake):
    card = {
        "kind": "free",
        "prompt": TREE,
        "answer": "It fixes one order.",
        "idea_units": '["x", "y"]',
    }
    assert grading.grade(card, CLOSE)["proposed"] == Rating.Again
