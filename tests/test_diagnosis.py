"""Inspect the evidence available after a miss, without writing to the deck."""

from datetime import timedelta

import pytest
from fsrs import Rating

from learn import diagnosis, lessons, llm, session, store

STACK = {
    "prompt": "Which element leaves a stack first?",
    "answer": "The most recent addition.",
    "idea_units": ["last in, first out"],
    "notes": "",
}
SEARCH = {
    "prompt": "How does a hash table locate an entry?",
    "answer": "A key's hash selects a bucket.",
    "idea_units": ["map the key to a bucket"],
    "notes": "",
}
SPLIT = {
    "kind": "split",
    "reason": "Stack order and hash table lookup are independent.",
    "cards": [STACK, SEARCH],
}


@pytest.fixture
def attempt(conn, fake):
    cid = store.add_card(
        conn,
        "What comes out first and how does a hash table find an entry?",
        "Last in, first out. A key's hash selects a bucket.",
        "test",
        idea_units=["last in, first out", "map a key to a bucket"],
    )
    store.record_review(conn, cid, Rating.Good, "", at=store.now() - timedelta(days=10))
    sid = session.start(conn)
    step = session.next_step(conn, sid)["step_id"]
    aid = session.submit(conn, sid, step, "close, it hashes the key")["attempt_id"]
    session.drain()
    session.answer_probe(conn, aid, "Oldest first")
    session.drain()
    return store.get_card(conn, cid), session._attempt(conn, aid)


def test_diagnose_with_follow_up_and_latest_tutor_exchange(conn, attempt, monkeypatch):
    card, att = attempt
    lessons.confused(conn, att["step_id"], question="Earlier exchange")
    lessons.confused(
        conn, att["step_id"], question="Did I confuse a queue with a stack?"
    )
    writes = conn.total_changes

    def respond(prompt, search=False):
        assert not search and not conn.in_transaction
        assert card["prompt"] in prompt and card["answer"] in prompt
        assert att["answer"] in prompt and "Oldest first" in prompt
        assert "Did I confuse a queue" in prompt and "Here is why." in prompt
        assert "Earlier exchange" not in prompt
        return SPLIT, "model"

    monkeypatch.setattr(llm, "ask", respond)
    assert diagnosis.check(conn, card, att) == SPLIT
    assert conn.total_changes == writes


@pytest.mark.parametrize("kind", ["gap", "slip", "uncertain"])
def test_no_repair_for_clear_card(conn, attempt, monkeypatch, kind):
    result = {"kind": kind, "reason": "A transposed digit.", "cards": []}
    monkeypatch.setattr(llm, "ask", lambda _: (result, "model"))
    assert diagnosis.check(conn, *attempt) == result


def test_valid_interpretation_rules_out_a_gap(conn, attempt, monkeypatch):
    card, att = attempt
    alternate = dict(att, other_reading="A queue also fits.")
    result = {"kind": "gap", "reason": "You forgot the order.", "cards": []}
    monkeypatch.setattr(llm, "ask", lambda _: (result, "model"))
    assert diagnosis.check(conn, card, alternate)["kind"] == "uncertain"
    result.update(kind="rewrite", reason="Name the container.", cards=[STACK])
    assert diagnosis.check(conn, card, alternate) == result


@pytest.mark.parametrize("kind", ["exact", "mc"])
def test_preserve_nonfree_card_content(conn, attempt, monkeypatch, kind):
    old, att = attempt
    card = dict(
        old, kind=kind, answer=STACK["answer"], idea_units="[]", explanation="Memo"
    )
    result = dict(SPLIT, kind="rewrite", cards=[{"prompt": STACK["prompt"]}])
    monkeypatch.setattr(llm, "ask", lambda _: (result, "model"))
    assert diagnosis.check(conn, card, att)["cards"] == [
        dict(STACK, idea_units=[], notes="Memo")
    ]
    result["cards"][0]["answer"] = "The oldest element."
    assert not diagnosis.check(conn, card, att)["cards"]
    result.update(SPLIT)
    assert not diagnosis.check(conn, card, att)["cards"]


@pytest.mark.parametrize(
    "response",
    [
        None,
        dict(SPLIT, kind=["split"]),
        dict(SPLIT, reason=""),
        dict(SPLIT, cards=[STACK]),
        dict(SPLIT, cards=[STACK, STACK]),
        dict(SPLIT, cards=[STACK, dict(SEARCH, answer=STACK["answer"])]),
        dict(SPLIT, cards=[STACK, dict(SEARCH, prompt="Why? Who?")]),
        dict(
            SPLIT, cards=[STACK, dict(SEARCH, prompt="Why the most recent addition?")]
        ),
        dict(SPLIT, cards=[STACK, dict(SEARCH, answer="x" * 8192)]),
        dict(SPLIT, cards=[STACK, dict(SEARCH, idea_units=[None])]),
    ],
)
def test_refuse_bad_proposal_as_a_whole(conn, attempt, monkeypatch, response):
    monkeypatch.setattr(llm, "ask", lambda _: (response, "model"))
    result = diagnosis.check(conn, *attempt)
    assert result["kind"] == "uncertain" and result["cards"] == []


def test_unavailable_model(conn, attempt, monkeypatch):
    def unavailable(_):
        raise OSError

    monkeypatch.setattr(llm, "ask", unavailable)
    result = diagnosis.check(conn, *attempt)
    assert result["kind"] == "uncertain" and result["cards"] == []
