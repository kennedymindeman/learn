import pytest
from fsrs import Rating
from test_session import CLOSE, TREE, TREE_UNITS, close_answer, review_rating

from learn import llm, session, store


@pytest.mark.parametrize("omitted", [False, True])
@pytest.mark.parametrize(
    "reply, also_shown, status, rating",
    [
        (
            "right: easy, type is always first",
            ["fixed hierarchy"],
            "right",
            Rating.Good,
        ),
        ("right: easy", [], "right", Rating.Hard),
        ("maybe", ["fixed hierarchy"], "wrong", Rating.Hard),
        ("right", "fixed hierarchy", "failed", Rating.Hard),
        ("right", ["unlisted"], "failed", Rating.Hard),
    ],
)
def test_follow_up_checks_both_answers_for_overlapping_ideas(
    conn, fake, monkeypatch, omitted, reply, also_shown, status, rating
):
    units = TREE_UNITS + ["fixed hierarchy"]

    def ask(prompt):
        result, model = fake(prompt)
        if "idea_units" in result:
            if omitted:
                result["idea_units"].pop()
            else:
                result["idea_units"][2]["present"] = False
        else:
            result["also_shown"] = also_shown
        return result, model

    monkeypatch.setattr(llm, "ask", ask)
    sid, aid, cid = close_answer(conn, units)
    session.answer_probe(conn, aid, reply)
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["probe"]["status"] == status
    assert fb["final"] == rating.name.lower()
    assert [m["present"] for m in fb["idea_units"]] == [
        status == "right",
        True,
        rating == Rating.Good,
    ]
    assert session.next_step(conn, sid) is None and review_rating(conn, cid) == rating
    _, check = fake.prompts
    assert all(text in check for text in [TREE, CLOSE, fake.probe, reply, *units])


def test_follow_up_keeps_the_requirements_from_before_an_edit(conn, fake):
    _, aid, cid = close_answer(conn)
    store.edit_card(conn, cid, idea_units=["new requirement"])
    session.answer_probe(conn, aid, "right")
    session.drain()
    assert session.feedback(conn, aid)["final"] == "good"
    assert "new requirement" not in fake.prompts[-1]


def test_edit_during_follow_up_preserves_an_unmarked_requirement(
    conn, fake, monkeypatch
):
    def skip_last(prompt):
        result, model = fake(prompt)
        if "idea_units" in result:
            result["idea_units"].pop()
        return result, model

    monkeypatch.setattr(llm, "ask", skip_last)
    units = TREE_UNITS + ["how to change the grouping"]
    sid, aid, cid = close_answer(conn, units)
    store.edit_card(conn, cid, idea_units=units + ["new requirement"])
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert fb["final"] == "hard" and fb["incomplete"]
    assert fb["idea_units"][-1] == {"unit": units[-1], "present": False}
    assert units[-1] in fake.prompts[-1] and "new requirement" not in fake.prompts[-1]
    assert (
        session.next_step(conn, sid) is None and review_rating(conn, cid) == Rating.Hard
    )
