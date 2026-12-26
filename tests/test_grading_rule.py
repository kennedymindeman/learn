"""Holds docs/grading-rule.md in place. Runs no model: it reads the saved run."""

import json
import sys
from pathlib import Path

import pytest
from fsrs import Rating

from learn import cli, grading, llm, session, store

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import grade_examples  # noqa: E402

RULE = "See docs/grading-rule.md: changing the rule needs Kennedy's approval."
RERUN = "Run `uv run python scripts/grade_examples.py` and commit the saved run."
EXAMPLES = json.loads(grade_examples.EXAMPLES.read_text(encoding="utf-8"))
RUN = json.loads(grade_examples.RUN.read_text(encoding="utf-8"))
PASS_OR_FAIL = {Rating.Again, Rating.Good}


def test_only_a_pass_or_a_fail_can_be_given_or_saved(conn):
    assert set(session.GRADES.values()) == PASS_OR_FAIL, RULE
    assert set(cli.GRADES.values()) == PASS_OR_FAIL, RULE
    cid = store.add_card(conn, "Q", "A", "src")
    for rating in Rating:
        if rating in PASS_OR_FAIL:
            store.record_review(conn, cid, rating, "")
        else:
            with pytest.raises(ValueError):
                store.record_review(conn, cid, rating, "")


@pytest.mark.parametrize("follow_up", [False, True])
@pytest.mark.parametrize("verdict", ["pass", "unclear", "fail", "close"])
def test_the_grader_proposes_only_a_pass_or_a_fail(monkeypatch, verdict, follow_up):
    reply = {
        "idea_units": [{"unit": "u", "asked": True, "present": False}],
        "verdict": verdict,
        "note": "",
        "has_other_reading": False,
        "other_reading": None,
    }
    if follow_up:
        reply["probe"] = {"unit": "u", "question": "Which?", "expects": "u"}
    monkeypatch.setattr(llm, "ask", lambda prompt: (reply, "fake"))
    card = {"kind": "free", "prompt": "Q", "answer": "A", "idea_units": '["u"]'}
    got = grading.grade(card, "an answer")
    # An unknown verdict is no grade at all.
    want = PASS_OR_FAIL if verdict != "close" else {None}
    assert got["proposed"] in want, RULE


def test_the_saved_run_is_for_these_prompts():
    changed = {
        name
        for name, mark in grade_examples.fingerprints().items()
        if RUN["prompts"].get(name) != mark
    }
    assert not changed, f"Changed grading prompts: {sorted(changed)}. {RERUN} {RULE}"


def test_the_saved_run_is_for_these_examples():
    want = {e["id"]: grade_examples.digest(e) for e in EXAMPLES}
    got = {name: o["example"] for name, o in RUN["outcomes"].items()}
    assert len(want) == len(EXAMPLES)  # no id used twice
    assert got == want, RERUN


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e["id"])
def test_the_saved_run_keeps_the_rule(example):
    assert set(example["expect"]) <= {"pass", "fail", "follow-up"}, RULE
    assert (len(example["expect"]) > 1) == bool(example.get("why_two"))
    assert RUN["outcomes"][example["id"]]["got"] in example["expect"], RULE
