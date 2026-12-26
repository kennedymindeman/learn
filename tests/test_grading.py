import json
import re

import pytest
from fsrs import Rating

from learn import checks, grading, llm, store


def card(conn, **kw):
    return store.get_card(
        conn,
        store.add_card(conn, "Why?", "Because X.", "s", idea_units=["X", "Y"], **kw),
    )


SQRT = "In Python, why does reassigning `math.sqrt` change behavior in files you didn't edit?"
SQRT_UNITS = [
    "Calls look up `sqrt` as an attribute on the shared `math` module object at call"
    " time, so they see the reassigned function.",
    "This is called monkey patching.",
    "Code that did `from math import sqrt` earlier keeps the original function.",
]


def test_the_shared_module_answer_gets_credit_for_what_was_asked(conn, monkeypatch):
    """Issue 76: "The code and math is shared between files." states the substance of the
    one idea the question asks for."""
    given = "The code and math is shared between files."
    prompts = []

    def ask(p):
        prompts.append(p)
        units = re.findall(r"^- (.*)$", p.split("Required idea units:")[1], re.M)
        return {
            "idea_units": [{"unit": u, "present": u == SQRT_UNITS[0]} for u in units],
            "verdict": "pass" if units == SQRT_UNITS[:1] else "unclear",
            "note": "Names the shared module.",
        }, "m"

    monkeypatch.setattr(llm, "ask", ask)
    # As it was stored: units 2 and 3 aren't asked for, and the checks now say so.
    old = store.get_card(
        conn,
        store.add_card(
            conn, SQRT, "Calls look it up on the module.", "s", idea_units=SQRT_UNITS
        ),
    )
    assert (
        len(checks.card_flaws(SQRT, SQRT_UNITS)) == 1
    )  # the name; the contrast is the critique's
    g = grading.grade(old, given)
    assert [m["present"] for m in g["idea_units"]] == [True, False, False]
    # The grader is told that paraphrase of the substance counts, with this very case.
    assert "The code and math is shared between files." in prompts[0]
    assert (
        "present when the answer states\n  its substance in other words" in prompts[0]
    )
    # Repaired to the one unit it asks for, the same answer passes.
    fixed = store.get_card(
        conn,
        store.add_card(
            conn,
            SQRT,
            "Calls look it up on the module.",
            "s2",
            idea_units=SQRT_UNITS[:1],
        ),
    )
    assert grading.grade(fixed, given)["proposed"] == Rating.Good


def test_a_card_without_idea_units_requires_only_what_it_asks(conn, fake):
    c = store.get_card(
        conn,
        store.add_card(
            conn,
            "What is a slug?",
            "A URL label. Django allows letters, digits, _ and -.",
            "s",
        ),
    )
    grading.grade(c, "the right one")
    stage1 = next(p for p in fake.prompts if p.startswith("You grade one"))
    assert grading.NO_UNITS in stage1
    assert "Names, terms, examples and contrast cases in\n  the reference" in stage1


def test_fail_needs_one_call(conn, fake):
    g = grading.grade(card(conn), "no idea really")
    assert (
        g["proposed"] == Rating.Again and g["prompt_version"] == grading.PROMPT_VERSION
    )
    assert g["model"] == "fake-model"
    assert [m["present"] for m in g["idea_units"]] == [False, False]
    assert len(fake.prompts) == 1
    # The idea units are listed in the stage-one prompt with the anti-leniency rules.
    assert "- X\n- Y" in fake.prompts[0] and "line-by-line narration" in fake.prompts[0]


def stage1_only(marks, verdict, note="n", **reply):
    def ask(p):
        assert p.startswith("You grade one")
        return {"idea_units": marks, "verdict": verdict, "note": note} | reply, "m"

    return ask


X_ONLY = [{"unit": "X", "present": True}, {"unit": "Y", "present": False}]
ABOUT_Y = {"unit": " y.", "question": " Y or not? ", "expects": "Y"}


@pytest.mark.parametrize("verdict", [" Unclear", "pass"])
@pytest.mark.parametrize("marks", [X_ONLY, X_ONLY[:1], X_ONLY[:1] * 2])
def test_a_missing_idea_gets_a_follow_up(conn, monkeypatch, verdict, marks):
    """Even when the grader says pass, or never marks the idea."""
    monkeypatch.setattr(llm, "ask", stage1_only(marks, verdict, probe=ABOUT_Y))
    g = grading.grade(card(conn), "X only")
    assert (g["proposed"], g["reason"], g["model"]) == (Rating.Again, "n", "m")
    assert g["idea_units"] == marks and g["prompt_version"] == grading.PROMPT_VERSION
    assert g["probe"] == {
        "unit": "Y",
        "question": "Y or not?",
        "expects": "Y",
        "prompt_version": grading.PROBE_VERSION,
    }


@pytest.mark.parametrize(
    "probe",
    [
        {"unit": "X", "question": "q?"},  # stated already
        {"unit": "Z", "question": "q?"},  # not one of the card's ideas
        {"unit": "Y", "question": " "},
        {"unit": None, "question": None},
        ["Y"],
        None,
    ],
)
def test_an_unclear_answer_without_a_usable_follow_up_passes(conn, monkeypatch, probe):
    monkeypatch.setattr(llm, "ask", stage1_only(X_ONLY, "unclear", probe=probe))
    g = grading.grade(card(conn), "X only")
    assert (g["proposed"], g["probe"]) == (Rating.Good, None)


def test_a_fail_or_another_reading_gets_no_follow_up(conn, monkeypatch):
    c = card(conn)
    monkeypatch.setattr(llm, "ask", stage1_only(X_ONLY, "fail", probe=ABOUT_Y))
    g = grading.grade(c, "X only")
    assert (g["proposed"], g["probe"]) == (Rating.Again, None)
    reading = {"has_other_reading": True, "other_reading": READING}
    monkeypatch.setattr(
        llm, "ask", stage1_only(X_ONLY, "unclear", probe=ABOUT_Y, **reading)
    )
    g = grading.grade(c, "X only")
    assert (g["proposed"], g["probe"]) == (Rating.Good, None)


def test_a_follow_up_check_must_say_true_or_false(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda p: ({"knows": "yes"}, "m"))
    with pytest.raises(TypeError):
        grading.check_probe(card(conn), ABOUT_Y, "X only", "Y")


def test_marks_match_their_units_by_name(conn, monkeypatch):
    """Case and a trailing period don't matter, nor does an idea the card doesn't require."""
    marks = [
        {"unit": "Y", "present": True},
        {"unit": " x.", "present": True},
        {"unit": "Z", "present": False},
    ]
    probe = {"unit": "Z", "question": "And Z?", "expects": "Z"}
    monkeypatch.setattr(llm, "ask", stage1_only(marks, "unclear", probe=probe))
    g = grading.grade(card(conn), "X and Y")
    assert (g["proposed"], g["probe"]) == (Rating.Good, None)


def test_fail_is_again_whatever_the_marks(conn, monkeypatch):
    marks = [{"unit": "X", "present": True}, {"unit": "Y", "present": True}]
    monkeypatch.setattr(llm, "ask", stage1_only(marks, "fail", "Wrong about X."))
    g = grading.grade(card(conn), "X and Y, wrongly")
    assert g["proposed"] == Rating.Again and g["idea_units"] == marks


def test_unknown_verdict_leaves_no_proposal(conn, monkeypatch):
    for reply in ({"verdict": "maybe"}, {"pass": True}):
        monkeypatch.setattr(
            llm,
            "ask",
            lambda p, r=reply: (
                {
                    "idea_units": [
                        {"unit": "X", "present": True},
                        {"unit": "Y", "present": True},
                    ],
                    "note": "?",
                }
                | r,
                "m",
            ),
        )
        g = grading.grade(card_q(conn, reply), "X and Y")
        assert g["proposed"] is None and "no proposal" in g["reason"], reply


def test_stage_one_failure_leaves_no_proposal(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", lambda p: ({"bad": 1}, "m"))
    g = grading.grade(card(conn), "X")
    assert g["proposed"] is None and "no proposal" in g["reason"]


def test_rule_graded_kinds_need_no_model(conn):
    # conftest makes any model call fail, so these prove no call was made.
    assert grading.grade(card(conn), "  ")["proposed"] == Rating.Again
    exact = store.get_card(conn, store.add_card(conn, "Q", "0", "s", kind="exact"))
    assert grading.grade(exact, "0.")["proposed"] == Rating.Good
    mc = store.get_card(
        conn, store.add_card(conn, "M", "a", "s", kind="mc", options=["a", "b", "c"])
    )
    assert grading.grade(mc, "a")["proposed"] == Rating.Good
    # A wrong pick asks for a second reading; when the model fails, the rule grade stands.
    g = grading.grade(mc, "b")
    assert (g["proposed"], g["model"], g["other_reading"]) == (
        Rating.Again,
        "rule",
        None,
    )
    assert json.loads(mc["options"]) == ["a", "b", "c"]


def test_timeout_leaves_no_proposal(conn, monkeypatch):
    import subprocess

    def slow(p, search=False):
        raise subprocess.TimeoutExpired("claude", 120)

    monkeypatch.setattr(llm, "ask", slow)
    g = grading.grade(card(conn), "X")
    assert g["proposed"] is None and "timed out" in g["reason"]


def test_any_malformed_mark_is_a_grader_failure(conn, monkeypatch):
    """He grades it himself rather than taking an Again the grader didn't mean."""
    monkeypatch.setattr(
        llm,
        "ask",
        lambda p: (
            {
                "idea_units": [
                    {"unit": "X", "present": True},
                    {"unit": 3, "present": "yes"},
                    "Y",
                ],
                "verdict": "pass",
                "note": "n",
            },
            "m",
        ),
    )
    assert grading.grade(card(conn), "X and Y")["proposed"] is None


def test_a_wholly_malformed_reply_is_a_grader_failure(conn, monkeypatch):
    for marks in ("X present", [], [{"unit": 1}, "Y"], None):
        monkeypatch.setattr(
            llm,
            "ask",
            lambda p, m=marks: ({"idea_units": m, "verdict": "pass", "note": "?"}, "m"),
        )
        g = grading.grade(card_q(conn, marks), "X and Y")
        assert g["proposed"] is None, marks


def card_q(conn, marks):
    return store.get_card(
        conn,
        store.add_card(
            conn, f"Why {marks!r}?", "Because X.", "s", idea_units=["X", "Y"]
        ),
    )


def exact_card(conn):
    return store.get_card(
        conn,
        store.add_card(
            conn,
            "What value does a successful fork() return inside the child process?",
            "0",
            "s",
            kind="exact",
        ),
    )


def judge(prompt):
    """Stub same-value judge: only "Zero" means 0."""
    assert prompt.startswith("Does this answer mean the same value")
    same = "Answer given: Zero" in prompt
    return {
        "same": same,
        "reason": "Zero is 0." if same else "1 is not 0.",
    }, "judge-model"


def test_exact_mismatch_is_judged_by_meaning(conn, monkeypatch):
    monkeypatch.setattr(llm, "ask", judge)
    c = exact_card(conn)
    g = grading.grade(c, "Zero")
    assert g["proposed"] == Rating.Good and g["model"] == "judge-model"
    g = grading.grade(c, "1")
    assert g["proposed"] == Rating.Again and g["reason"] == "1 is not 0."
    assert g["model"] == "judge-model"


def test_exact_match_makes_no_model_call(conn):
    # conftest makes any model call fail, so this proves no call was made.
    g = grading.grade(exact_card(conn), " 0. ")
    assert g["proposed"] == Rating.Good and g["model"] == "rule"


def test_exact_judge_failure_leaves_no_proposal(conn, monkeypatch):
    def down(p):
        raise RuntimeError("down")

    c = exact_card(conn)
    for ask in (down, lambda p: ({"same": "yes"}, "m"), lambda p: (["same"], "m")):
        monkeypatch.setattr(llm, "ask", ask)
        g = grading.grade(c, "Zero")
        assert g["proposed"] is None and "no proposal" in g["reason"]


EXTRACTION = (
    "A new study groups items differently. If the extraction code follows the proposed"
    " approach, does it need rewriting?"
)
READING = (
    '"the extraction code" can mean the current folder-walking code, which does need'
    " rewriting; the answer took it that way."
)
EXTRACTION_UNITS = ["no rewrite: grouping is data in the one table"]


def test_an_answer_right_under_a_second_reading_passes(conn, monkeypatch):
    """Issue 58: the learner answered from the current method, which the question's
    wording allows; that is the question's fault, so Good, with the reading named."""
    c = store.get_card(
        conn,
        store.add_card(
            conn,
            EXTRACTION,
            "No: a new grouping is a new column value, not new code.",
            "s",
            idea_units=EXTRACTION_UNITS,
        ),
    )
    marks = [{"unit": EXTRACTION_UNITS[0], "present": False}]

    def stage1(other, verdict="fail"):
        return lambda p: (
            {
                "idea_units": marks,
                "verdict": verdict,
                "note": "Expected no.",
                "has_other_reading": other is not None,
                "other_reading": other,
            },
            "m",
        )

    monkeypatch.setattr(llm, "ask", stage1(f" {READING} "))
    g = grading.grade(c, "Yes, the queries change.")
    assert g["proposed"] == Rating.Good and g["other_reading"] == READING
    assert g["reason"] == f"Right under another reading: {READING} Expected no."
    assert g["prompt_version"] == grading.PROMPT_VERSION
    # Wrong under every reading: still Again, with no reading.
    for none in (None, "", "  ", 3):
        monkeypatch.setattr(llm, "ask", stage1(none))
        g = grading.grade(c, "Yes, the queries change.")
        assert g["proposed"] == Rating.Again and g["other_reading"] is None, none
    # An unclear answer gets the reading too.
    monkeypatch.setattr(llm, "ask", stage1(READING, "unclear"))
    assert grading.grade(c, "Probably.")["other_reading"] == READING


def test_a_pass_ignores_a_second_reading(conn, monkeypatch):
    def ask(p):
        return {
            "idea_units": [
                {"unit": "X", "present": True},
                {"unit": "Y", "present": True},
            ],
            "verdict": "pass",
            "note": "Both.",
            "has_other_reading": True,
            "other_reading": READING,
        }, "m"

    monkeypatch.setattr(llm, "ask", ask)
    g = grading.grade(card(conn), "X and Y")
    assert g["proposed"] == Rating.Good and g["other_reading"] is None
    assert g["reason"] == "Both."


def test_the_grader_is_asked_for_a_second_reading(conn, fake):
    grading.grade(card(conn), "no idea really")
    assert "right under another reasonable reading" in fake.prompts[0]
    assert "(which approach, which code, which version)" in fake.prompts[0]
    assert '"has_other_reading": true or false' in fake.prompts[0]
    assert '"other_reading": null or' in fake.prompts[0]


def test_an_exact_card_right_under_a_second_reading_passes(conn, fake):
    """PR 63 review: the issue's own yes/no check is the short answer the lesson writer
    makes an exact card, so the same-value check asks for a second reading too."""
    c = store.get_card(conn, store.add_card(conn, EXTRACTION, "No", "s", kind="exact"))
    fake.other_reading = READING
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Good, READING)
    assert g["reason"] == f"Right under another reading: {READING} a different value"
    assert "right under another reasonable reading" in fake.prompts[0]
    assert '"other_reading": null or' in fake.prompts[0]
    fake.other_reading = None  # wrong under every reading: Again
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Again, None)


def test_a_wrong_pick_right_under_a_second_reading_passes(conn, fake):
    """Only a wrong pick asks the model, once; a right pick stays rule-graded."""
    c = store.get_card(
        conn,
        store.add_card(
            conn,
            EXTRACTION,
            "No",
            "s",
            kind="mc",
            options=["Yes", "No", "Only the queries"],
        ),
    )
    fake.other_reading = READING
    assert grading.grade(c, "No")["proposed"] == Rating.Good and fake.prompts == []
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Good, READING)
    assert (
        g["reason"] == f"Right under another reading: {READING} Not the right option."
    )
    assert len(fake.prompts) == 1 and "Option picked: Yes" in fake.prompts[0]
    assert "Options: Yes; No; Only the queries" in fake.prompts[0]
    fake.other_reading = None
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Again, None)


def test_only_has_other_reading_true_is_a_second_reading(conn, fake, monkeypatch):
    """#65: the grader's has_other_reading decides, whatever other_reading's text says. With
    it false, or left out, the miss stays Again and nothing is flagged, on every kind of
    card; with it true, the reading counts."""
    free = store.get_card(
        conn,
        store.add_card(
            conn, EXTRACTION, "No: one table.", "s", idea_units=EXTRACTION_UNITS
        ),
    )
    exact = store.get_card(
        conn, store.add_card(conn, EXTRACTION + " ", "No", "s", kind="exact")
    )
    mc = store.get_card(
        conn,
        store.add_card(
            conn, EXTRACTION + "  ", "No", "s", kind="mc", options=["Yes", "No"]
        ),
    )
    fake.has_other_reading = False
    for junk in (
        "null",
        "N/A",
        "false",
        "undefined",
        '"null"',
        "—",
        "There is no other reading.",
        READING,
    ):
        fake.other_reading = junk
        for c in (free, exact, mc):
            g = grading.grade(c, "Yes")
            assert (g["proposed"], g["other_reading"]) == (Rating.Again, None), (
                junk,
                c["kind"],
            )
    fake.has_other_reading = True
    for c in (free, exact, mc):
        assert grading.grade(c, "Yes")["other_reading"] == READING, c["kind"]
    monkeypatch.setattr(
        llm,
        "ask",
        lambda p: (  # the flag left out: no reading
            {
                "idea_units": [{"unit": EXTRACTION_UNITS[0], "present": False}],
                "verdict": "fail",
                "note": "n",
                "other_reading": READING,
            },
            "m",
        ),
    )
    assert grading.grade(free, "Yes")["other_reading"] is None


def test_a_unit_marked_both_present_and_absent_is_not_present(conn, monkeypatch):
    """PR 70 review: the code can't tell which of two opposite marks is right, so the unit
    counts as missing and a follow-up on it can be asked. With no units listed, too."""
    bare = store.get_card(conn, store.add_card(conn, "Why not?", "Because.", "s"))
    both = [
        {"unit": "Y", "present": True},
        {"unit": "y.", "present": False},
        {"unit": "X", "present": True},
    ]
    for c in (card(conn), bare):
        for marks in (both, both[::-1]):
            monkeypatch.setattr(llm, "ask", stage1_only(marks, "pass", probe=ABOUT_Y))
            assert grading.grade(c, "X and Y")["probe"]["question"] == "Y or not?"


def test_an_exact_judge_reason_that_is_not_text_is_left_out(conn, monkeypatch):
    """#72: as for stage one and two, no "None" or Python repr reaches the learner's note."""
    c = exact_card(conn)
    for why in (None, 3, ["x"]):
        monkeypatch.setattr(
            llm, "ask", lambda p, why=why: ({"same": False, "reason": why}, "m")
        )
        assert grading.grade(c, "1")["reason"] == "", why
        monkeypatch.setattr(
            llm,
            "ask",
            lambda p, why=why: (
                {
                    "same": False,
                    "reason": why,
                    "has_other_reading": True,
                    "other_reading": READING,
                },
                "m",
            ),
        )
        assert (
            grading.grade(c, "1")["reason"] == f"Right under another reading: {READING}"
        ), why


@pytest.mark.parametrize("verdict", ["pass", "unclear", "fail"])
@pytest.mark.parametrize("note", [None, 0, False, ["a"], {"k": "v"}])
def test_a_note_that_is_not_text_is_left_out(conn, monkeypatch, verdict, note):
    """PR 70 review: no "None" or Python repr reaches the learner's note."""
    monkeypatch.setattr(llm, "ask", stage1_only(X_ONLY, verdict, note))
    assert grading.grade(card(conn), "X")["reason"] == ""


def test_a_true_flag_with_a_placeholder_reading_is_no_reading(conn, fake):
    """PR 70 review: has_other_reading true with "null", "N/A" or the like contradicts
    itself; as before the flag, that is no reading: Again, nothing flagged."""
    free = store.get_card(
        conn,
        store.add_card(
            conn, EXTRACTION, "No: one table.", "s", idea_units=EXTRACTION_UNITS
        ),
    )
    exact = store.get_card(
        conn, store.add_card(conn, EXTRACTION + " ", "No", "s", kind="exact")
    )
    mc = store.get_card(
        conn,
        store.add_card(
            conn, EXTRACTION + "  ", "No", "s", kind="mc", options=["Yes", "No"]
        ),
    )
    fake.has_other_reading = True
    for junk in ("null", "N/A", "none", "None.", "", " (n/a) "):
        fake.other_reading = junk
        for c in (free, exact, mc):
            g = grading.grade(c, "Yes")
            assert (g["proposed"], g["other_reading"]) == (Rating.Again, None), (
                junk,
                c["kind"],
            )


def test_the_grader_is_told_to_copy_each_unit_exactly(conn, fake):
    grading.grade(card(conn), "no idea really")
    assert "copy the unit's text exactly as it is listed above" in fake.prompts[0]
