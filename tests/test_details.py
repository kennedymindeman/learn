"""An idea the question doesn't ask for is a detail: shown, never held against the answer."""

import json
from datetime import timedelta

import pytest
from fsrs import Rating

from learn import drafts, grading, llm, session, store

CMD, WHY = "run the command", "it needs admin rights"


def mark(unit, present, **asked):
    return {"unit": unit, "present": present} | asked


def due(conn, units=(CMD, WHY), prompt="Which command fixes this?"):
    cid = store.add_card(conn, prompt, "Run it.", "s", idea_units=units)
    at = store.now() - timedelta(days=10)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin="lesson")
    return cid


def grader(monkeypatch, marks, verdict="pass", **reply):
    prompts = []

    def ask(prompt):
        prompts.append(prompt)
        if prompt.startswith("You grade one"):
            return {"idea_units": marks, "verdict": verdict, "note": "n"} | reply, "m"
        return {
            "knows": "right" in prompt.split("His reply:")[1],
            "also_shown": [],
        }, "m"

    monkeypatch.setattr(llm, "ask", ask)
    return prompts


def review(conn, given="an answer"):
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], given)["attempt_id"]
    session.drain()
    return sid, aid


def rating(conn, cid):
    return conn.execute(
        "SELECT rating FROM review_logs WHERE card_id = ? AND origin = 'review'", (cid,)
    ).fetchone()[0]


@pytest.mark.parametrize("verdict, note", [("pass", "n"), ("close", " ")])
def test_a_missing_detail_passes_and_is_shown(conn, monkeypatch, verdict, note):
    cid = due(conn)
    probe = {"unit": WHY, "question": "What rights?", "expects": "admin"}
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, verdict, probe=probe, note=note)
    sid, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"], fb["incomplete"]) == ("correct", "good", False)
    assert (
        fb["details"] == [WHY] and fb["probe"] is None
    )  # never a follow-up on a detail
    assert [m["unit"] for m in fb["idea_units"]] == [
        CMD
    ]  # older clients: nothing missing
    assert session.next_step(conn, sid) is None and rating(conn, cid) == Rating.Good


@pytest.mark.parametrize(
    "doubt, expected",
    [
        (None, "good"),
        ("", "good"),
        (["prob"], "good"),
        ("sudo", "good"),  # what it left out isn't in the answer
        ("Prob", "hard"),
    ],
)
def test_only_the_answers_own_doubt_makes_a_pass_hard(
    conn, monkeypatch, doubt, expected
):
    cid = due(conn)
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, grade="hard", reason="It lacks sudo.", doubt=doubt)
    sid, aid = review(conn, "prob xcodebuild")
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"], fb["details"]) == ("correct", expected, [WHY])
    assert session.next_step(conn, sid) is None
    assert rating(conn, cid) == grading.PASS_GRADES[expected]


@pytest.mark.parametrize("detail_present", [True, False])
def test_a_close_answer_with_a_correction_keeps_it(conn, monkeypatch, detail_present):
    cid = due(conn, ("X floats while Y sinks", "e.g. cork"))
    marks = [
        mark("X floats while Y sinks", True, asked=True),
        mark("e.g. cork", detail_present, asked=False),
    ]
    note = "You left out that Y sinks."
    grader(monkeypatch, marks, "close", note=note, answers_some=True)
    sid, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"]) == ("almost", "hard")
    assert fb["note"].endswith(note)
    assert session.next_step(conn, sid) is None and rating(conn, cid) == Rating.Hard


@pytest.mark.parametrize(
    "answers_some, stated, result",
    [
        (True, False, "almost"),  # a near miss on a card with one asked idea
        (False, False, "incorrect"),  # true, but it doesn't answer the question
        (False, True, "incorrect"),  # the idea only repeats the question
        (None, False, "incorrect"),
        ("true", False, "incorrect"),
        (1, False, "incorrect"),
        (None, True, "almost"),  # without a value, a stated idea still counts
        ("false", True, "almost"),
    ],
)
def test_a_close_answer_is_almost_only_if_it_gives_some_of_the_answer(
    conn, monkeypatch, answers_some, stated, result
):
    cid = due(conn, ("X floats", "Y sinks"), "How do X and Y differ?")
    marks = [mark("X floats", stated, asked=True), mark("Y sinks", False, asked=True)]
    grader(monkeypatch, marks, "close", answers_some=answers_some)
    sid, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"], fb["incomplete"]) == (result, "hard", True)
    assert session.next_step(conn, sid) is None and rating(conn, cid) == Rating.Hard


def test_a_right_follow_up_makes_a_partial_answer_almost(conn, monkeypatch):
    due(conn, ("X floats", "Y sinks"), "How do X and Y differ?")
    marks = [mark("X floats", False, asked=True), mark("Y sinks", False, asked=True)]
    probe = {"unit": "Y sinks", "question": "And Y?", "expects": "sinks"}
    grader(monkeypatch, marks, "close", probe=probe, answers_some=False)
    _, aid = review(conn)
    assert session.feedback(conn, aid)["result"] == "incorrect"
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"]) == ("almost", "hard")


def test_a_practice_pass_mentions_a_left_out_detail(conn, monkeypatch):
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, note="", grade="good")
    data = {"prompt": "Q", "answer": "A", "idea_units": [CMD, WHY]}
    assert drafts._feedback(data, "an answer")[0] == (
        f"Correct. Also worth knowing: {WHY}"
    )


def test_a_missing_part_the_question_asks_for_is_almost_and_hard(conn, monkeypatch):
    """Both sides of a comparison stay required, and the note names only the missing side."""
    units = ("X floats", "Y sinks", "e.g. cork")
    cid = due(conn, units, "How do X and Y differ?")
    marks = [
        mark(units[0], True, asked=True),
        mark(units[1], False, asked=True),
        mark(units[2], False, asked=False),
    ]
    grader(monkeypatch, marks)
    sid, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"], fb["incomplete"]) == ("almost", "hard", True)
    assert fb["note"] == "1 of 2 ideas; not marked as stated: Y sinks."
    assert fb["details"] == ["e.g. cork"]
    assert session.next_step(conn, sid) is None and rating(conn, cid) == Rating.Hard


def test_a_wrong_claim_fails_even_when_only_details_are_missing(conn, monkeypatch):
    due(conn)
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, "fail")
    fb = session.feedback(conn, review(conn)[1])
    assert (fb["result"], fb["final"]) == ("incorrect", "again")


@pytest.mark.parametrize("given", ["", "I don't know"])
def test_no_answer_still_fails(conn, monkeypatch, given):
    c = store.get_card(conn, due(conn))
    marks = [mark(CMD, False, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, "fail")
    assert grading.grade(c, given)["proposed"] == Rating.Again


@pytest.mark.parametrize(
    "marks",
    [
        [mark(WHY, False)],  # as recorded before the grader marked details
        [mark(WHY, False, asked=None)],
        [mark(WHY, False, asked="false")],
        [mark(WHY, False, asked=0)],
        [],
        [mark("admin rights, renamed", False, asked=False)],
        [
            mark(WHY, False, asked=False),
            mark("It needs admin rights.", False, asked=True),
        ],
    ],
)
def test_a_malformed_or_missing_mark_keeps_the_idea_required(conn, monkeypatch, marks):
    c = store.get_card(conn, due(conn))
    grader(monkeypatch, [mark(CMD, True, asked=True), *marks])
    g = grading.grade(c, "an answer")
    assert g["proposed"] == Rating.Hard
    assert g["reason"] == f"1 of 2 ideas; not marked as stated: {WHY}."


def test_a_grader_that_calls_every_idea_a_detail_cannot_pass_an_answer(
    conn, monkeypatch
):
    c = store.get_card(conn, due(conn))
    marks = [mark(CMD, False, asked=False), mark(WHY, True, asked=False)]
    grader(monkeypatch, marks)
    assert grading.grade(c, "an answer")["proposed"] == Rating.Hard
    assert grading.missing_details([CMD, WHY], marks) == []


def test_a_card_without_ideas_drops_the_details_the_grader_named(conn, monkeypatch):
    due(conn, ())
    marks = [mark("A", True, asked=True), mark("B", False, asked=False)]
    grader(monkeypatch, marks)
    fb = session.feedback(conn, review(conn)[1])
    assert (fb["result"], fb["details"]) == ("correct", ["B"])


def test_a_right_follow_up_passes_with_a_detail_still_missing(conn, monkeypatch):
    units = ("X floats", "Y sinks", "e.g. cork")
    cid = due(conn, units)
    marks = [
        mark(units[0], True, asked=True),
        mark(units[1], False, asked=True),
        mark(units[2], False, asked=False),
    ]
    probe = {"unit": units[1], "question": "And Y?", "expects": "sinks"}
    prompts = grader(monkeypatch, marks, "close", probe=probe)
    sid, aid = review(conn)
    assert session.feedback(conn, aid)["probe"]["question"] == "And Y?"
    session.answer_probe(conn, aid, "right")
    session.drain()
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"], fb["details"]) == (
        "correct",
        "good",
        ["e.g. cork"],
    )
    assert "Other missing ideas: []" in prompts[-1]  # the detail isn't checked
    assert session.next_step(conn, sid) is None and rating(conn, cid) == Rating.Good


def test_result_is_null_until_there_is_a_grade(conn, monkeypatch):
    due(conn)
    monkeypatch.setattr(llm, "ask", lambda prompt: ({"bad": 1}, "m"))
    _, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert fb["needs_grade"] and fb["result"] is None
    with conn:
        conn.execute(
            "UPDATE attempts SET grade_status = 'pending' WHERE id = ?", (aid,)
        )
    assert session.feedback(conn, aid)["result"] is None
    for grade, result in (
        ("again", "incorrect"),
        ("hard", "correct"),
        ("good", "correct"),
    ):
        assert session.set_grade(conn, aid, grade)["result"] == result


def test_a_grade_recorded_before_details_keeps_its_meaning(conn, monkeypatch):
    """No asked mark means every listed idea was required, and the rating is untouched."""
    cid = due(conn)
    marks = [mark(CMD, True), mark(WHY, False)]
    grader(monkeypatch, marks, "close")
    sid, aid = review(conn)
    session.next_step(conn, sid)
    with conn:
        conn.execute(
            "UPDATE attempts SET prompt_version = 'grade-v10' WHERE id = ?", (aid,)
        )
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["incomplete"], fb["details"]) == ("almost", True, [])
    assert fb["idea_units"] == marks and rating(conn, cid) == Rating.Hard


@pytest.mark.parametrize("stated, result", [(True, "almost"), (False, "incorrect")])
def test_a_grade_recorded_without_a_result_reads_its_marks(
    conn, monkeypatch, stated, result
):
    due(conn)
    grader(monkeypatch, [mark(CMD, stated), mark(WHY, False)], "close")
    _, aid = review(conn)
    with conn:
        conn.execute("UPDATE attempts SET result = NULL WHERE id = ?", (aid,))
    assert session.feedback(conn, aid)["result"] == result


def test_only_the_current_prompt_version_is_reused(conn, monkeypatch):
    """A repeat of a pass that left out a detail is reused; one under v10 is graded again."""
    due(conn)
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    prompts = grader(monkeypatch, marks)
    sid, first = review(conn)
    session.next_step(conn, sid)

    def again():
        later = store.now() + timedelta(days=900)
        monkeypatch.setattr(store, "now", lambda: later)
        sid, aid = review(conn)
        session.next_step(conn, sid)
        return aid

    second = again()
    assert len(prompts) == 1 and session.feedback(conn, second)["details"] == [WHY]
    with conn:
        conn.execute(
            "UPDATE attempts SET prompt_version = 'grade-v10' WHERE id = ?", (second,)
        )
    again()
    assert grading.PROMPT_VERSION == "grade-v11" and len(prompts) == 2
    assert (
        json.loads(conn.execute("SELECT idea_units FROM attempts").fetchone()[0])
        == marks
    )


def test_the_grader_is_asked_what_the_question_asks_for(conn, monkeypatch):
    c = store.get_card(conn, due(conn))
    prompts = grader(
        monkeypatch, [mark(CMD, True, asked=True), mark(WHY, True, asked=True)]
    )
    grading.grade(c, "an answer")
    assert '"asked": true, "present": true' in prompts[0]
    assert '"How do X and Y differ?"\n  asks for both sides' in prompts[0]
    assert "one complete reason is enough unless the\n  wording asks" in prompts[0]
    assert "Nothing the answer leaves out makes it Hard" in prompts[0]
    assert '"answers_some": true or false' in prompts[0]
