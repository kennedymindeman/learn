import json
import re

import pytest
from fsrs import Rating

from learn import checks, grading, llm, store
from conftest import FakeLLM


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
            "verdict": "pass" if units == SQRT_UNITS[:1] else "close",
            "grade": "hard",
            "doubt": "The code and math",
            "reason": "plain but right",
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
    assert g["proposed"] == Rating.Hard and g["reason"].startswith(
        "1 of 3 ideas."
    )  # close
    assert [m["present"] for m in g["idea_units"]] == [
        True,
        False,
        False,
    ]  # partial credit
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
    assert grading.grade(fixed, given)["proposed"] == Rating.Hard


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


def test_pass_includes_the_rating_in_one_call(conn, monkeypatch):
    for stage2, want in [
        ("easy", Rating.Easy),
        ("hard", Rating.Hard),
        ("nonsense", Rating.Good),
    ]:
        fake = FakeLLM(stage2=stage2)
        monkeypatch.setattr(llm, "ask", fake)
        c = store.get_card(
            conn, store.add_card(conn, f"Q{stage2}", "A", "s", idea_units=["u"])
        )
        assert grading.grade(c, "the right answer")["proposed"] == want
        assert len(fake.prompts) == 1 and '"grade": "hard|good|easy"' in fake.prompts[0]


def stage1_only(marks, verdict, note="n"):
    """An Easy rating must never lift a miss to a pass."""

    def ask(p):
        assert p.startswith("You grade one")
        return {
            "idea_units": marks,
            "verdict": verdict,
            "note": note,
            "grade": "easy",
        }, "m"

    return ask


def test_absent_unit_is_only_close_even_if_model_says_pass(conn, monkeypatch):
    c = card(conn)
    marks = [{"unit": "X", "present": True}, {"unit": "Y", "present": False}]
    monkeypatch.setattr(
        llm,
        "ask",
        lambda p: (
            {
                "idea_units": marks,
                "verdict": "pass",
                "grade": "easy",
                "probe": {"unit": "Y", "question": "What else?", "expects": "Y"},
            },
            "m",
        ),
    )
    g = grading.grade(c, "X only")
    assert g["proposed"] == Rating.Hard
    assert grading.probe(c, "X only", g)["unit"] == "Y"


def test_pass_with_fewer_marks_than_units_is_hard(conn, monkeypatch):
    monkeypatch.setattr(
        llm, "ask", stage1_only([{"unit": "X", "present": True}], "pass")
    )
    assert grading.grade(card(conn), "X only")["proposed"] == Rating.Hard


def test_a_pass_whose_marks_name_an_unrequired_unit_is_hard(conn, monkeypatch):
    """#27: The marks name X and Z, so Y was never marked and the rating stays Hard."""
    monkeypatch.setattr(
        llm,
        "ask",
        stage1_only(
            [{"unit": "X", "present": True}, {"unit": "Z", "present": True}], "pass"
        ),
    )
    assert grading.grade(card(conn), "X and Z")["proposed"] == Rating.Hard


def test_marks_match_their_units_by_name(conn, monkeypatch):
    """Case and a trailing period don't matter; an idea the card doesn't require, marked
    absent, doesn't keep a full pass from stage two."""
    marks = [
        {"unit": "Y", "present": True},
        {"unit": " x.", "present": True},
        {"unit": "Z", "present": False},
    ]
    asked = []

    def ask(p):
        asked.append(p)
        return {
            "idea_units": marks,
            "verdict": "pass",
            "note": "Both.",
            "grade": "easy",
        }, "m"

    monkeypatch.setattr(llm, "ask", ask)
    assert grading.grade(card(conn), "X and Y")["proposed"] == Rating.Easy
    assert len(asked) == 1


RUNS = "What does a single row of the runs table represent?"
RUN_SHEET = "One test run, as listed on the run sheet."


def test_stage_two_says_why_it_picked_hard_or_easy(conn, monkeypatch):
    """#50: "One run" passed stage one and stage two rated it Hard, but the learner saw only
    stage one's note. A Hard or Easy now carries stage two's reason; Good, the default,
    adds nothing."""
    for stage2, why in (
        ("hard", " Hard, not Good: fine"),
        ("easy", " Easy, not Good: fine"),
        ("good", ""),
    ):
        monkeypatch.setattr(llm, "ask", FakeLLM(stage2=stage2))
        c = store.get_card(
            conn,
            store.add_card(
                conn, f"{RUNS} {stage2}", RUN_SHEET, "s", idea_units=["one test run"]
            ),
        )
        assert grading.grade(c, "right: one run")["reason"] == "ok" + why, stage2


def test_stage_two_is_told_a_terse_complete_answer_is_good(conn, fake):
    """#50: a short answer that states every idea is Good, not "barely enough"."""
    c = store.get_card(
        conn, store.add_card(conn, RUNS, RUN_SHEET, "s", idea_units=["one test run"])
    )
    grading.grade(c, "right: one run")
    (stage2,) = fake.prompts
    assert 'a short answer is not "barely enough"' in stage2
    assert (
        "a terse\nanswer that states every idea, even in a few words, is Good" in stage2
    )


def test_close_is_hard_and_skips_stage_two(conn, monkeypatch):
    marks = [{"unit": "X", "present": True}, {"unit": "Y", "present": False}]
    monkeypatch.setattr(
        llm, "ask", stage1_only(marks, " Close", "Right about X; Y is missing.")
    )
    g = grading.grade(card(conn), "X only")
    assert (
        g["proposed"] == Rating.Hard and g["idea_units"] == marks and g["model"] == "m"
    )
    assert g["reason"] == "1 of 2 ideas. Right about X; Y is missing."
    assert g["prompt_version"] == grading.PROMPT_VERSION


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


def test_missing_rating_defaults_to_good(conn, monkeypatch):
    def ask(p):
        if p.startswith("You grade one"):
            return {
                "idea_units": [
                    {"unit": "X", "present": True},
                    {"unit": "Y", "present": True},
                ],
                "verdict": "pass",
                "note": "",
            }, "m"
        raise RuntimeError("down")

    monkeypatch.setattr(llm, "ask", ask)
    assert grading.grade(card(conn), "X and Y")["proposed"] == Rating.Good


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
    assert (
        grading.grade(mc, "a")["proposed"] == Rating.Hard
    )  # correct choice is not Good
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
                "note": "close",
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


def test_partial_credit_counts_out_of_the_required_units(conn, monkeypatch):
    """#83: the grader marking fewer ideas than the card requires doesn't shrink the
    denominator; with no units listed, the ideas the grader named are the denominator."""
    bare = store.get_card(conn, store.add_card(conn, "Why not?", "Because.", "s"))
    one = [{"unit": "X", "present": True}]
    three = one + [{"unit": u, "present": False} for u in ("Y", "Z")]
    for c, marks, want in (
        (card(conn), one, "1 of 2 ideas."),
        (bare, three, "1 of 3 ideas."),
    ):
        monkeypatch.setattr(
            llm,
            "ask",
            lambda p, marks=marks: (
                {"idea_units": marks, "verdict": "fail", "note": "missing Y"},
                "m",
            ),
        )
        g = grading.grade(c, "X")
        assert g["proposed"] == Rating.Again and g["reason"].startswith(want)


def test_a_present_mark_for_an_unrequired_idea_earns_no_credit(conn, monkeypatch):
    """#84 review: units A and B both absent, an extra idea C present: no partial credit."""
    c = store.get_card(
        conn, store.add_card(conn, "Why?", "A and B.", "s", idea_units=["A", "B"])
    )
    marks = [
        {"unit": "A", "present": False},
        {"unit": "B", "present": False},
        {"unit": "C", "present": True},
    ]
    monkeypatch.setattr(
        llm,
        "ask",
        lambda p: (
            {"idea_units": marks, "verdict": "fail", "note": "missing A and B"},
            "m",
        ),
    )
    g = grading.grade(c, "C")
    assert g["proposed"] == Rating.Again and g["reason"] == "missing A and B"


EXTRACTION = (
    "A new study groups items differently. If the extraction code follows the proposed"
    " approach, does it need rewriting?"
)
READING = (
    '"the extraction code" can mean the current folder-walking code, which does need'
    " rewriting; the answer took it that way."
)
EXTRACTION_UNITS = ["no rewrite: grouping is data in the one table"]


def test_an_answer_right_under_a_second_reading_is_hard_not_again(conn, monkeypatch):
    """Issue 58: the learner answered from the current method, which the question's
    wording allows; that is the question's fault, so Hard, with the reading named."""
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
    assert g["proposed"] == Rating.Hard and g["other_reading"] == READING
    assert g["reason"] == f"Right under another reading: {READING} Expected no."
    assert g["prompt_version"] == grading.PROMPT_VERSION
    # Wrong under every reading: still Again, with no reading.
    for none in (None, "", "  ", 3):
        monkeypatch.setattr(llm, "ask", stage1(none))
        g = grading.grade(c, "Yes, the queries change.")
        assert g["proposed"] == Rating.Again and g["other_reading"] is None, none
    # A close answer stays Hard and gets the reading too.
    monkeypatch.setattr(llm, "ask", stage1(READING, "close"))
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


def test_a_follow_up_is_asked_only_for_a_close_answer_and_a_listed_missing_unit(
    conn, monkeypatch
):
    """#61: A fail, a pass, a second reading or a malformed candidate gets no follow-up."""
    c = card(conn)
    marks = [{"unit": "X", "present": True}, {"unit": "Y", "present": False}]
    valid = {"unit": " y.", "question": " Y or not? ", "expects": "Y"}
    close = {
        "proposed": Rating.Hard,
        "idea_units": marks,
        "other_reading": None,
        "probe": valid,
    }
    asked = []
    monkeypatch.setattr(llm, "ask", lambda p: asked.append(p))
    for g in (
        {**close, "proposed": Rating.Again},
        {**close, "other_reading": "r"},
        {**close, "idea_units": [marks[0]]},
        {**close, "idea_units": None},
    ):
        assert grading.probe(c, "X only", g) is None
    for reply in (
        {"unit": "X", "question": "q?"},
        {"unit": "Y", "question": " "},
        {"unit": None, "question": None},
        ["Y"],
        None,
    ):
        assert grading.probe(c, "X only", close | {"probe": reply}) is None, reply
    assert grading.probe(c, "X only", close) == {
        "unit": "Y",
        "question": "Y or not?",
        "expects": "Y",
        "prompt_version": "probe-v2",
    }
    assert asked == []
    monkeypatch.setattr(llm, "ask", lambda p: ({"knows": "yes"}, "m"))
    with pytest.raises(TypeError):
        grading.check_probe(c, {"unit": "Y", "question": "q", "expects": "Y"}, "Y")


def test_an_exact_card_right_under_a_second_reading_is_hard_not_again(conn, fake):
    """PR 63 review: the issue's own yes/no check is the short answer the lesson writer
    makes an exact card, so the same-value check asks for a second reading too."""
    c = store.get_card(conn, store.add_card(conn, EXTRACTION, "No", "s", kind="exact"))
    fake.other_reading = READING
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Hard, READING)
    assert g["reason"] == f"Right under another reading: {READING} a different value"
    assert "right under another reasonable reading" in fake.prompts[0]
    assert '"other_reading": null or' in fake.prompts[0]
    fake.other_reading = None  # wrong under every reading: Again
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Again, None)


def test_a_wrong_pick_right_under_a_second_reading_is_hard_not_again(conn, fake):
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
    assert grading.grade(c, "No")["proposed"] == Rating.Hard and fake.prompts == []
    g = grading.grade(c, "Yes")
    assert (g["proposed"], g["other_reading"]) == (Rating.Hard, READING)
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


def test_a_pass_lowered_to_hard_ignores_a_second_reading(conn, monkeypatch):
    """A pass verdict missing a required unit is Hard by rule, as before: like a full pass,
    it takes no reading, so its reason is unchanged and its card isn't flagged."""
    monkeypatch.setattr(
        llm,
        "ask",
        lambda p: (
            {
                "idea_units": [
                    {"unit": "X", "present": True},
                    {"unit": "Y", "present": False},
                ],
                "verdict": "pass",
                "note": "Right about X.",
                "has_other_reading": True,
                "other_reading": READING,
            },
            "m",
        ),
    )
    g = grading.grade(card(conn), "X")
    assert (g["proposed"], g["other_reading"]) == (Rating.Hard, None)
    assert g["reason"] == "1 of 2 ideas; not marked as stated: Y."


def test_a_unit_marked_both_present_and_absent_is_not_present(conn, monkeypatch):
    """PR 70 review: the code can't tell which of two opposite marks is right, so the unit
    counts as unmarked: Hard, with no stage-two call that could raise it."""
    for marks in (
        [
            {"unit": "X", "present": True},
            {"unit": "X", "present": False},
            {"unit": "Y", "present": True},
        ],
        [
            {"unit": "X", "present": False},
            {"unit": "x.", "present": True},
            {"unit": "Y", "present": True},
        ],
    ):
        monkeypatch.setattr(llm, "ask", stage1_only(marks, "pass"))
        g = grading.grade(card_q(conn, marks), "X and Y")
        assert g["proposed"] == Rating.Hard, marks
        assert g["reason"] == "1 of 2 ideas; not marked as stated: X.", marks


def test_a_pass_with_every_unit_renamed_says_which_units_were_unmarked(
    conn, monkeypatch
):
    """PR 70 review: a pass whose marks match no required unit by name is Hard (#27), and its
    note counts by name too, so it names the units and never says every idea was there."""
    marks = [
        {"unit": "the X", "present": True},
        {"unit": "Y, roughly", "present": True},
    ]
    monkeypatch.setattr(llm, "ask", stage1_only(marks, "pass", "Both ideas."))
    g = grading.grade(card(conn), "X and Y")
    assert g["proposed"] == Rating.Hard
    assert g["reason"] == "0 of 2 ideas; not marked as stated: X; Y."
    # #27's case names the one unit never marked.
    monkeypatch.setattr(
        llm,
        "ask",
        stage1_only(
            [{"unit": "X", "present": True}, {"unit": "Z", "present": True}],
            "pass",
            "Both.",
        ),
    )
    assert grading.grade(card_q(conn, "Z"), "X and Z")["reason"] == (
        "1 of 2 ideas; not marked as stated: Y."
    )


def test_a_close_answer_with_renamed_units_earns_credit_only_by_name(conn, monkeypatch):
    """A renamed mark counts for no required unit, in the note and after a right follow-up:
    Good needs every required unit marked present by name."""
    marks = [{"unit": "the X", "present": True}, {"unit": "Y", "present": False}]
    monkeypatch.setattr(llm, "ask", stage1_only(marks, "close", "Right about X."))
    assert grading.grade(card(conn), "X")["reason"] == "Right about X."
    marks, proposed, note = grading.probed(["X", "Y"], marks, "Y")
    assert proposed == Rating.Hard
    assert (
        note
        == 'Your follow-up showed "Y", so it counts. 1 of 2 ideas; still missing: X.'
    )
    _, proposed, note = grading.probed(
        ["u"], [{"unit": "renamed u", "present": False}], "renamed u"
    )
    assert proposed == Rating.Hard and note.endswith("still missing: u.")


def test_a_follow_up_is_offered_only_on_a_mark_named_as_a_required_unit(
    conn, monkeypatch
):
    """#72: a right reply to a follow-up on a renamed unit could never count, so none is
    offered and the close note stands. A mark named as its unit, by the same name matching,
    still gets one, and on a card with no units every idea the grader named is required."""

    def ask(p, marks):
        assert '"probe"' in p
        return {
            "idea_units": marks,
            "verdict": "close",
            "note": "Close.",
            "probe": {"unit": marks[-1]["unit"], "question": "q?", "expects": "e"},
        }, "m"

    one = store.get_card(
        conn, store.add_card(conn, "Why u?", "u.", "s", idea_units=["u"])
    )
    bare = store.get_card(conn, store.add_card(conn, "Why not?", "Because.", "s"))
    for c, marks, note in (
        (one, [{"unit": "renamed u", "present": False}], "Close."),
        (
            card(conn),
            [{"unit": "X", "present": True}, {"unit": "the Y", "present": False}],
            "1 of 2 ideas. Close.",
        ),
    ):
        monkeypatch.setattr(llm, "ask", lambda p, marks=marks: ask(p, marks))
        g = grading.grade(c, "an answer")
        assert (g["proposed"], g["reason"]) == (Rating.Hard, note), marks
        assert grading.probe(c, "an answer", g) is None, marks
    for c, marks in (
        (
            card_q(conn, "y."),
            [{"unit": "X", "present": True}, {"unit": "y.", "present": False}],
        ),
        (bare, [{"unit": "A", "present": True}, {"unit": "B", "present": False}]),
    ):
        monkeypatch.setattr(llm, "ask", lambda p, marks=marks: ask(p, marks))
        g = grading.grade(c, "an answer")
        p = grading.probe(c, "an answer", g)
        assert p["unit"] == marks[1]["unit"], marks
        _, proposed, _ = grading.probed(
            json.loads(c["idea_units"]), g["idea_units"], p["unit"]
        )
        assert proposed == Rating.Good, marks


def test_a_no_unit_pass_with_contradicting_marks_counts_each_idea_once(
    conn, monkeypatch
):
    """#72: with no units listed, an idea the grader marked both present and absent is one
    idea, unmarked, as on a card that lists it."""
    marks = [
        {"unit": "A", "present": True},
        {"unit": "A", "present": False},
        {"unit": "B", "present": True},
    ]
    monkeypatch.setattr(llm, "ask", stage1_only(marks, "pass"))
    g = grading.grade(
        store.get_card(conn, store.add_card(conn, "Why not?", "Because.", "s")),
        "A and B",
    )
    assert (g["proposed"], g["reason"]) == (
        Rating.Hard,
        "1 of 2 ideas; not marked as stated: A.",
    )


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


def test_a_note_or_reason_that_is_not_text_is_left_out(conn, monkeypatch):
    """PR 70 review: no "None" or Python repr reaches the learner's note."""
    marks = [{"unit": "X", "present": True}, {"unit": "Y", "present": True}]
    for note in (None, 0, False, ["a"], {"k": "v"}):

        def ask(p, note=note):
            return {
                "idea_units": marks,
                "verdict": "pass",
                "note": note,
                "grade": "hard",
                "doubt": "X",
                "reason": "why",
            }, "m"

        monkeypatch.setattr(llm, "ask", ask)
        assert grading.grade(card_q(conn, note), "X and Y")["reason"] == (
            "Hard, not Good: why"
        ), note
        monkeypatch.setattr(
            llm,
            "ask",
            stage1_only(marks[:1] + [marks[1] | {"present": False}], "close", note),
        )
        assert (
            grading.grade(card_q(conn, f"close {note}"), "X")["reason"]
            == "1 of 2 ideas."
        ), note
    for why in ({"a": 1}, True, 3, ["x"]):

        def ask(p, why=why):
            return {
                "idea_units": marks,
                "verdict": "pass",
                "note": "n",
                "grade": "hard",
                "doubt": "X",
                "reason": why,
            }, "m"

        monkeypatch.setattr(llm, "ask", ask)
        g = grading.grade(card_q(conn, f"why {why}"), "X and Y")
        assert (g["proposed"], g["reason"]) == (Rating.Hard, "n"), why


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


def test_a_right_follow_up_counts_for_every_mark_that_names_its_unit():
    """A unit the grader marked absent twice, spelled two ways: a right follow-up on it
    turns both marks present, so the note never says it counts while it stays missing."""
    twice = [{"unit": "Y", "present": False}, {"unit": "y.", "present": False}]
    marks, proposed, note = grading.probed(["Y"], twice, "Y")
    assert [m["present"] for m in marks] == [True, True]
    assert proposed == Rating.Good
    assert note == 'Your follow-up showed "Y", so every idea is there.'
    marks = [{"unit": "X", "present": True}, *twice]
    _, proposed, note = grading.probed(["X", "Y"], marks, "Y")
    assert proposed == Rating.Good and note.endswith("so every idea is there.")
    # A card with no units: the ideas the grader named are the required ones.
    marks = [
        {"unit": "A", "present": False},
        {"unit": "a.", "present": False},
        {"unit": "B", "present": True},
    ]
    _, proposed, note = grading.probed([], marks, "A")
    assert proposed == Rating.Good and note.endswith("so every idea is there.")
