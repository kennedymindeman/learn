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
        return {"knows": "right" in prompt.split("His reply:")[1]}, "m"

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


@pytest.mark.parametrize("verdict, note", [("pass", "n"), ("unclear", "")])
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


def test_a_practice_pass_mentions_a_left_out_detail(conn, monkeypatch):
    marks = [mark(CMD, True, asked=True), mark(WHY, False, asked=False)]
    grader(monkeypatch, marks, note="")
    data = {"prompt": "Q", "answer": "A", "idea_units": [CMD, WHY]}
    assert drafts._feedback(data, "an answer")[0] == (
        f"Correct. Also worth knowing: {WHY}"
    )


@pytest.mark.parametrize("verdict", ["pass", "unclear"])
def test_a_missing_part_the_question_asks_for_gets_a_follow_up(
    conn, monkeypatch, verdict
):
    """Both sides of a comparison stay required, even when the grader calls it a pass."""
    units = ("X floats", "Y sinks", "e.g. cork")
    due(conn, units, "How do X and Y differ?")
    marks = [
        mark(units[0], True, asked=True),
        mark(units[1], False, asked=True),
        mark(units[2], False, asked=False),
    ]
    probe = {"unit": "Y sinks", "question": "And Y?", "expects": "sinks"}
    grader(monkeypatch, marks, verdict, probe=probe)
    _, aid = review(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["probe"]["question"]) == (None, "And Y?")
    assert fb["details"] == ["e.g. cork"]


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
    probe = {"unit": WHY, "question": "What rights?", "expects": "admin"}
    grader(monkeypatch, [mark(CMD, True, asked=True), *marks], probe=probe)
    g = grading.grade(c, "an answer")
    assert g["proposed"] == Rating.Again and g["probe"]["unit"] == WHY


def test_a_grader_that_calls_every_idea_a_detail_can_still_ask_about_one(
    conn, monkeypatch
):
    c = store.get_card(conn, due(conn))
    marks = [mark(CMD, False, asked=False), mark(WHY, True, asked=False)]
    probe = {"unit": CMD, "question": "Which one?", "expects": "the command"}
    grader(monkeypatch, marks, probe=probe)
    assert grading.grade(c, "an answer")["probe"]["unit"] == CMD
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
    grader(monkeypatch, marks, "unclear", probe=probe)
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
        ("good", "correct"),
        ("hard", "correct"),  # iPhone build 300 can send these two
        ("easy", "correct"),
    ):
        fb = session.set_grade(conn, aid, grade)
        assert fb["result"] == result and fb["final"] in ("again", "good")


def record(conn, aid, **fields):
    with conn:
        conn.execute(
            f"UPDATE attempts SET {', '.join(f'{k} = ?' for k in fields)} WHERE id = ?",
            (*fields.values(), aid),
        )


@pytest.mark.parametrize(
    "marks, stored, result",
    [
        ([mark(CMD, True), mark(WHY, True)], None, "correct"),
        ([mark(CMD, True), mark(WHY, True)], "almost", "correct"),
        ([mark(CMD, True, asked=True), mark(WHY, False, asked=False)], None, "correct"),
        # No asked mark, from before details: every listed idea was required.
        ([mark(CMD, True), mark(WHY, False)], "almost", "incorrect"),
        ([mark(CMD, False), mark(WHY, False)], "incorrect", "incorrect"),
        ([mark(CMD, True)], None, "incorrect"),  # one the grader never marked
    ],
)
def test_an_old_hard_grade_reads_as_a_pass_or_a_fail(
    conn, monkeypatch, marks, stored, result
):
    """The row itself, its rating and its due date stay as they were."""
    cid = due(conn)
    grader(monkeypatch, [mark(CMD, True), mark(WHY, True)])
    sid, aid = review(conn)
    session.next_step(conn, sid)
    record(
        conn,
        aid,
        proposed=2,
        final=2,
        result=stored,
        idea_units=json.dumps(marks),
        prompt_version="grade-v11",
    )
    with conn:
        conn.execute("UPDATE review_logs SET rating = 2 WHERE attempt_id = ?", (aid,))

    def rows():
        return [
            [tuple(r) for r in conn.execute(f"SELECT * FROM {t}")]
            for t in ("attempts", "review_logs", "cards")
        ]

    before = rows()
    session.recover(conn)
    fb = session.feedback(conn, aid)
    assert (fb["result"], fb["final"]) == (result, "hard")
    assert rows() == before and rating(conn, cid) == Rating.Hard
    # Regrading it is a new grade.
    fb = session.set_grade(conn, aid, "good")
    assert (fb["result"], fb["final"], fb["rescheduled"]) == ("correct", "good", True)
    assert rating(conn, cid) == Rating.Good


@pytest.mark.parametrize("present, expected", [(True, "Good"), (False, "Again")])
def test_an_old_hard_grade_not_yet_applied_applies_as_a_pass_or_a_fail(
    conn, monkeypatch, present, expected
):
    """The server was updated after the grade and before he moved on."""
    cid = due(conn)
    grader(monkeypatch, [mark(CMD, True), mark(WHY, True)])
    sid, aid = review(conn)
    marks = json.dumps([mark(CMD, True), mark(WHY, present)])
    record(conn, aid, proposed=2, final=2, idea_units=marks)
    session.next_step(conn, sid)
    assert session.feedback(conn, aid)["applied"]
    assert Rating(rating(conn, cid)).name == expected


def test_only_the_current_prompt_version_is_reused(conn, monkeypatch):
    """A repeat of a pass that left out a detail is reused; one under v11 is graded again."""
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
            "UPDATE attempts SET prompt_version = 'grade-v11' WHERE id = ?", (second,)
        )
    again()
    assert grading.PROMPT_VERSION == "grade-v12" and len(prompts) == 2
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
