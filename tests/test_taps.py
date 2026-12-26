"""A never-answered card's first question after it is shown is a tap (issue 150)."""

import json
import re
import threading
import time
from datetime import timedelta

import pytest
from fsrs import Rating
from test_never_answered import assert_as_if_new, call, due_card, no_fuzz  # noqa: F401

from learn import (
    api,
    audit,
    cli,
    llm,
    mcp_server,
    reading,
    repairs,
    session,
    store,
    taps,
)

PROMPT = "Why does a stack return the newest item?"
ANSWER = "Items leave from the top, where the newest one was put. A queue differs."
RIGHT = "Items leave from the end they join"
WRONG = [
    "Items leave from the opposite end they join",
    "Items leave in a random order each time",
    "Items leave once they are sorted by size",
    "Items leave after a timer for each one ends",
]


class Options:
    """Writes and checks options, and passes every other prompt on to `fake`."""

    def __init__(self, fake):
        self.fake, self.calls = fake, []
        self.write, self.check = {"right": RIGHT, "wrong": WRONG}, [RIGHT]
        self.go = threading.Event()  # cleared: the model is still writing
        self.go.set()

    def __call__(self, prompt, search=False):
        assert not search
        if prompt.startswith("He has just read this flash card"):
            self.calls.append("write")
            assert self.go.wait(20)
            reply = self.write
        elif prompt.startswith("Here is a flash card and some possible answers"):
            self.calls.append("check")
            assert "wrong" not in prompt.split("Possible answers:")[1].split("Which")[0]
            listed = dict(
                (text, int(n)) for n, text in re.findall(r"^(\d)\. (.*)$", prompt, re.M)
            )
            reply = self.check
            if isinstance(reply, list):
                reply = {"right": [listed[o] for o in reply]}
        else:
            return self.fake(prompt, search)
        if isinstance(reply, Exception):
            raise reply
        return reply, "fake-model"


@pytest.fixture
def options(fake, monkeypatch):
    out = Options(fake)
    monkeypatch.setattr(llm, "ask", out)
    yield out
    out.go.set()


def new_card(conn, prompt=PROMPT, **fields):
    fields = {"answer": ANSWER, "explanation": "Think of plates."} | fields
    return due_card(conn, prompt, **fields)


def shown(conn, **fields):
    """A card shown in a new session, its options written: (card id, session id)."""
    cid, sid = new_card(conn, **fields), session.start(conn)
    assert session.next_step(conn, sid)["kind"] == "explain"
    session.drain(options=True)
    return cid, sid


def tap(conn, sid, answer, step=None):
    step = step or session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], answer)["attempt_id"]
    session.drain(options=True)
    return aid


def content(conn):
    """Every stored card and review, for proving that nothing rewrote one."""
    return [
        [tuple(r) for r in conn.execute(f"SELECT * FROM {t}")]
        for t in ("cards", "review_logs", "card_versions")
    ]


def test_a_shown_card_is_asked_as_a_pick_and_stays_free_recall(conn, options):
    new_card(conn)
    before, sid = content(conn), session.start(conn)
    assert session.next_step(conn, sid)["kind"] == "explain"
    session.drain(options=True)
    step = session.next_step(conn, sid)
    assert (step["kind"], step["type"], step["prompt"]) == ("question", "mc", PROMPT)
    assert len(step["options"]) == 3 and RIGHT in step["options"]
    assert set(step["options"]) < {RIGHT, *WRONG}
    assert not step["guess"] and not step["retry"]
    assert "answer" not in step and ANSWER not in json.dumps(step)
    assert options.calls == ["write", "check"]
    assert content(conn) == before
    assert store.get_card(conn, step["card_id"])["options"] is None


def test_a_right_tap_passes_and_recall_comes_the_next_day(conn, options, monkeypatch):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    out = session.submit(conn, sid, step["step_id"], RIGHT)
    assert out["reference"] == RIGHT
    assert out["explanation"] == f"The full answer: {ANSWER}\n\nThink of plates."
    session.drain(options=True)
    fb = session.feedback(conn, out["attempt_id"])
    assert (fb["proposed"], fb["final"], fb["note"]) == (
        "good",
        "good",
        "Correct choice.",
    )
    assert (fb["reference"], fb["explanation"]) == (RIGHT, out["explanation"])
    assert not fb["incomplete"] and not fb["repair_available"] and fb["probe"] is None
    assert session.next_step(conn, sid) is None  # no retry
    assert_as_if_new(conn, cid, out["attempt_id"], Rating.Good, next_day=True)
    card = store.get_card(conn, cid)
    assert (card["kind"], card["answer"], card["version"]) == ("free", ANSWER, 1)
    received = session._attempt(conn, out["attempt_id"])["received_at"]
    due = store.datetime.fromisoformat(card["due"])
    assert due - store.datetime.fromisoformat(received) == timedelta(days=1)
    monkeypatch.setattr(store, "now", lambda: due)
    step = session.next_step(conn, session.start(conn, replaces=sid))
    assert (step["card_id"], step["type"]) == (cid, "free") and "options" not in step
    assert options.calls == ["write", "check"]


@pytest.mark.parametrize("answer", ["right", "wrong"])
def test_a_wrong_tap_is_a_miss_retried_by_free_recall(conn, options, answer):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    wrong = next(o for o in step["options"] if o != RIGHT)
    aid = tap(conn, sid, wrong, step)
    assert session.feedback(conn, aid)["final"] == "again"
    retry = session.next_step(conn, sid)
    assert (retry["card_id"], retry["retry"], retry["type"]) == (cid, True, "free")
    assert "options" not in retry
    assert_as_if_new(conn, cid, aid, Rating.Again)
    out = session.submit(conn, sid, retry["step_id"], answer)
    session.drain(options=True)
    assert out["reference"] == ANSWER  # the retry is the card's own question
    due = store.get_card(conn, cid)["due"]
    again = session.next_step(conn, sid)
    assert (again is None) == (answer == "right")
    assert store.get_card(conn, cid)["due"] == due


@pytest.mark.parametrize("first, then", [(RIGHT, "again"), (WRONG[0], "good")])
def test_an_override_schedules_as_if_new(conn, options, first, then):
    cid, sid = shown(conn)
    aid = tap(conn, sid, first)
    session.next_step(conn, sid)
    given = session.feedback(conn, aid)["final"]
    assert {given, then} == {"again", "good"}
    retries = "SELECT count(*) FROM steps WHERE retry = 1 AND done_at IS NULL"
    for grade in (then, given, then):
        assert session.set_grade(conn, aid, grade)["rescheduled"]
        assert_as_if_new(conn, cid, aid, session.GRADES[grade], next_day=True)
    if then == "again":
        assert conn.execute(retries).fetchone()[0] == 1
    fb = session.feedback(conn, aid)
    assert (fb["reference"], fb["answer"]) == (RIGHT, first)


def test_options_that_come_late_are_never_used(conn, options):
    options.go.clear()
    cid, sid = new_card(conn), session.start(conn)
    session.next_step(conn, sid)
    step = session.next_step(conn, sid)  # returns while the model still writes
    assert step["type"] == "free" and "options" not in step
    options.go.set()
    session.drain(options=True)
    assert conn.execute("SELECT tap FROM steps WHERE kind = 'explain'").fetchone()[
        0
    ]  # they did arrive
    assert session.next_step(conn, sid) == step
    again = session.next_step(conn, session.start(conn, replaces=sid))
    assert (again["card_id"], again["type"]) == (cid, "free")


@pytest.mark.parametrize(
    "write",
    [
        OSError("no model"),
        None,
        [],
        {"right": RIGHT},
        {"right": RIGHT, "wrong": None},
        {"right": RIGHT, "wrong": []},
        {"right": RIGHT, "wrong": WRONG[:1]},
        {"right": RIGHT, "wrong": [1, 2]},
        {"right": None, "wrong": WRONG},
        {"right": " ", "wrong": WRONG},
        {"right": RIGHT, "wrong": ["", " "]},
        {"right": "Two\nlines", "wrong": WRONG},
        {"right": RIGHT, "wrong": [RIGHT.upper() + ".", WRONG[0]]},
        {"right": RIGHT, "wrong": ["Short", "Tiny"]},  # the longest is the answer
        {"right": RIGHT, "wrong": [f"{WRONG[0]} always", f"{WRONG[1]} never"]},
        {"right": "Newest leaves", "wrong": ["By a timer that ends", "By sorted size"]},
    ],
)
def test_options_that_fail_a_check_leave_free_recall(conn, options, write):
    options.write = write
    _, sid = shown(conn)
    assert session.next_step(conn, sid)["type"] == "free"
    assert options.calls == ["write"]


@pytest.mark.parametrize(
    "check",
    [
        OSError("no model"),
        None,
        {},
        {"right": None},
        {"right": []},
        {"right": [9]},
        {"right": ["1"]},
        {"right": [True]},
        [WRONG[0]],
        [RIGHT, *WRONG[:3]],  # one wrong option left
    ],
)
def test_options_the_model_check_refuses_leave_free_recall(conn, options, check):
    options.check = check
    _, sid = shown(conn)
    assert session.next_step(conn, sid)["type"] == "free"
    assert options.calls == ["write", "check"]


def test_an_option_that_may_also_be_right_is_left_out(conn, options):
    options.check = [RIGHT, WRONG[0], WRONG[2]]
    _, sid = shown(conn)
    got = session.next_step(conn, sid)["options"]
    assert set(got) == {RIGHT, WRONG[1], WRONG[3]}


def test_the_right_option_has_no_fixed_place(options):
    card = {"prompt": PROMPT, "answer": ANSWER}
    places = {
        (made := taps.make(card))["options"].index(made["answer"]) for _ in range(100)
    }
    assert places == {0, 1, 2}


def test_reading_the_question_again_changes_nothing(conn, options):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    with store.connect() as other:  # a restarted server
        assert session.next_step(other, sid) == step
        assert session.next_step(other, sid, leaving=step["step_id"]) == step
    # Left unanswered, it comes in another session with the same options and order.
    options.write = OSError("not asked again")
    sid = session.start(conn, replaces=sid)
    again = session.next_step(conn, sid)
    assert again["step_id"] != step["step_id"]
    assert (again["card_id"], again["options"]) == (cid, step["options"])
    assert options.calls == ["write", "check"]


def test_a_grade_lost_in_a_restart_is_still_a_tap(conn, options, monkeypatch):
    _, sid = shown(conn)
    step = session.next_step(conn, sid)
    monkeypatch.setattr(session, "_spawn_grade", lambda *_: False)
    aid = session.submit(conn, sid, step["step_id"], RIGHT)["attempt_id"]
    monkeypatch.undo()
    monkeypatch.setattr(llm, "ask", options)
    session.recover(conn)
    session.drain(options=True)
    fb = session.feedback(conn, aid)
    assert (fb["final"], fb["note"]) == ("good", "Correct choice.")


def test_a_lost_answer_sent_again_gets_the_same_feedback(conn, options, call):  # noqa: F811
    _, sid = shown(conn)
    left = conn.execute("SELECT id FROM steps").fetchone()[0]
    step = call("POST", f"/sessions/{sid}/next", {"leaving": left})[1]
    assert step["type"] == "mc"
    # Its reply lost, the next call gets the same question.
    assert call("POST", f"/sessions/{sid}/next", {"leaving": left})[1] == step
    body = {"step_id": step["step_id"], "answer": RIGHT}
    first = call("POST", f"/sessions/{sid}/attempts", body)
    assert first[0] == 201 and first[1]["reference"] == RIGHT
    code, out = call("POST", f"/sessions/{sid}/attempts", body)
    assert (code, out["attempt_id"]) == (409, first[1]["attempt_id"])
    session.drain(options=True)
    fb = call("GET", f"/attempts/{out['attempt_id']}")[1]
    assert (fb["reference"], fb["answer"], fb["final"]) == (RIGHT, RIGHT, "good")


def test_a_one_card_session_asks_a_shown_card_as_a_pick(conn, options):
    cid, sid = shown(conn)
    session.end(conn, sid)
    sid = session.start(conn, single=True, card_id=cid)
    step = session.next_step(conn, sid)
    assert (step["card_id"], step["type"]) == (cid, "mc")
    aid = tap(conn, sid, RIGHT, step)
    assert session.next_step(conn, sid) is None
    assert_as_if_new(conn, cid, aid, Rating.Good, next_day=True)


def test_other_cards_get_no_options(conn, options, monkeypatch):
    new_card(conn, prompt="Exact?", kind="exact", answer="A")
    new_card(conn, prompt="Pick?", kind="mc", answer="A", options=["A", "B", "C"])
    book = new_card(conn, prompt="Book?")
    title = reading.book_title
    monkeypatch.setattr(
        reading,
        "book_title",
        lambda conn, cid: "A book" if cid == book else title(conn, cid),
    )
    answered = due_card(conn, "Old?", "lesson")
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert (step["card_id"], step["type"]) == (answered, "free")
    tap(conn, sid, "right", step)
    for _ in range(3):
        assert session.next_step(conn, sid)["kind"] == "explain"
    session.drain(options=True)
    assert options.calls == []


def test_a_card_edited_before_it_is_asked_is_asked_by_recall(conn, options):
    cid, sid = shown(conn)
    store.edit_card(conn, cid, prompt="Which item leaves a stack first?")
    step = session.next_step(conn, sid)
    assert (step["type"], step["prompt"]) == (
        "free",
        "Which item leaves a stack first?",
    )


def test_an_edit_of_the_explanation_keeps_the_options(conn, options):
    cid, sid = shown(conn)
    store.edit_card(conn, cid, explanation="Think of trays.")
    step = session.next_step(conn, sid)
    aid = tap(conn, sid, next(o for o in step["options"] if o != RIGHT), step)
    assert session._attempt(conn, aid)["card_version"] == 2
    assert session.feedback(conn, aid)["repair_available"]


def test_a_card_edited_while_it_is_asked_keeps_its_question(conn, options):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    store.edit_card(conn, cid, answer="The newest item sits on top.")
    assert session.next_step(conn, sid) == step
    aid = tap(conn, sid, RIGHT, step)
    # The answer is to the old wording: no review, and the new one is asked by recall.
    step = session.next_step(conn, sid)
    assert (step["card_id"], step["type"]) == (cid, "free")
    logs = conn.execute("SELECT count(*) FROM review_logs WHERE attempt_id = ?", (aid,))
    assert logs.fetchone()[0] == 0


def test_i_dont_know_shows_the_right_option(conn, options):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    out = session.dont_know(conn, step["step_id"])
    assert out["reference"] == RIGHT and ANSWER in out["explanation"]
    retry = session.next_step(conn, sid)
    assert (retry["card_id"], retry["type"]) == (cid, "free")


def test_the_tutor_sees_the_question_as_it_was_asked(conn, options, fake, call):  # noqa: F811
    _, sid = shown(conn)
    step = session.next_step(conn, sid)
    listed = "; ".join(step["options"])
    path = f"/steps/{step['step_id']}/confusing"
    assert call("POST", path, {"reason": "unclear"})[0] == 200
    reworded = next(p for p in fake.prompts if p.startswith("Reword this practice"))
    assert f"Options: {listed}" in reworded
    tap(conn, sid, RIGHT, step)
    assert call("POST", path, {"question": "Why the end?"})[0] == 200
    assert f"Options: {listed}" in fake.prompts[-1]
    assert f"Reference answer: {RIGHT}" in fake.prompts[-1]
    assert ANSWER in fake.prompts[-1] and "Grade: passed" in fake.prompts[-1]


def test_a_repair_after_a_wrong_tap_keeps_a_free_recall_card(
    conn, options, monkeypatch
):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    aid = tap(conn, sid, next(o for o in step["options"] if o != RIGHT), step)
    assert session.feedback(conn, aid)["repair_available"]
    part = {
        "prompt": "Which element leaves a stack first?",
        "answer": "The most recent addition.",
        "idea_units": ["last in, first out"],
        "notes": "",
    }
    seen, ask = [], llm.ask

    def diagnose(prompt, search=False):
        if not prompt.startswith("Review one missed card"):
            return ask(prompt, search)
        seen.append(json.loads(prompt[prompt.rindex("\n\n") :]))
        return {"kind": "rewrite", "reason": "Name it.", "cards": [part]}, "fake"

    monkeypatch.setattr(llm, "ask", diagnose)
    view = repairs.act(conn, aid, {"action": "check"})
    assert (view["state"], view["cards"]) == ("question", [{"prompt": part["prompt"]}])
    assert seen[0]["answer_was_a_tap_on_one_of"] == step["options"]
    assert (seen[0]["card"]["kind"], seen[0]["card"]["answer"]) == ("free", ANSWER)
    body = {"index": 0, "given": "right", "revision": view["revision"]}
    view = repairs.act(conn, aid, {"action": "try"} | body)
    view = api.post_repair(conn, {"action": "save", "revision": view["revision"]}, aid)[
        1
    ]
    assert view["state"] == "saved"
    card = store.get_card(conn, cid)
    assert (card["kind"], card["prompt"]) == ("free", part["prompt"])
    assert (card["answer"], card["options"]) == (part["answer"], None)


def test_an_answer_he_must_grade_shows_the_right_option(conn, options, monkeypatch):
    _, sid = shown(conn)
    step = session.next_step(conn, sid)

    def broken(*_):
        raise RuntimeError("no grade")

    monkeypatch.setattr(session.grading, "grade", broken)
    tap(conn, sid, RIGHT, step)
    waiting = session.needs_grade(conn)
    assert [(w["answer"], w["reference"]) for w in waiting] == [(RIGHT, RIGHT)]


def test_a_missed_recall_after_a_right_tap_is_a_first_miss(conn, options, monkeypatch):
    """A right tap must not read as an earlier miss."""
    cid, sid = shown(conn)
    tap(conn, sid, RIGHT)
    session.next_step(conn, sid)
    due = store.datetime.fromisoformat(store.get_card(conn, cid)["due"])
    monkeypatch.setattr(store, "now", lambda: due)
    aid = tap(conn, session.start(conn, replaces=sid), "wrong")
    fb = session.feedback(conn, aid)
    assert fb["final"] == "again" and fb["tutor_question"] is None


def test_an_old_database_gets_the_column_and_keeps_its_rows(conn, options):
    cid, sid = new_card(conn), session.start(conn)
    session.next_step(conn, sid)
    session.drain(options=True)
    with conn:
        conn.execute("ALTER TABLE steps DROP COLUMN tap")
    before = content(conn)
    steps = [tuple(r) for r in conn.execute("SELECT * FROM steps")]
    path = store.db_path_of(conn)
    conn.close()
    with store.connect(path) as db:
        assert content(db) == before
        assert [tuple(r) for r in db.execute("SELECT * FROM steps")] == [
            (*r, None) for r in steps
        ]
        # Shown before the upgrade, with no options: asked by recall.
        step = session.next_step(db, sid)
        assert (step["card_id"], step["type"]) == (cid, "free")


PHONE = {"device": "iPhone17,1", "input_mode": "tap"}


@pytest.fixture
def tapped(conn, options, call):  # noqa: F811
    """A card he has just tapped on the phone: (card id, session id, try an edit)."""
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    body = {"step_id": step["step_id"], "answer": RIGHT, "client": PHONE}
    assert call("POST", f"/sessions/{sid}/attempts", body)[1]["reference"] == RIGHT
    session.drain(options=True)
    return cid, sid, lambda **fields: call("POST", f"/cards/{cid}", fields)


@pytest.mark.parametrize(
    "fields",
    [
        {"answer": RIGHT + " (LIFO)"},
        {"answer": RIGHT},
        {"answer": RIGHT + " (LIFO)", "prompt": "Why does a stack work so?"},
        {"answer": "The end they join"},
    ],
)
def test_an_edit_from_a_tapped_question_keeps_the_full_answer(conn, tapped, fields):
    before = content(conn)
    code, out = tapped[2](**fields)
    assert code == 409 and "short option" in out["error"]
    assert "attempt_id" not in out and "card_id" not in out  # the app shows the error
    assert content(conn) == before


def test_a_dont_know_or_a_later_session_keeps_the_full_answer(conn, options, call):  # noqa: F811
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    session.dont_know(conn, step["step_id"])
    session.next_step(conn, session.start(conn, replaces=sid))
    assert call("POST", f"/cards/{cid}", {"answer": RIGHT + "."})[0] == 409
    assert store.get_card(conn, cid)["answer"] == ANSWER


def recall(conn, sid, monkeypatch, device, know=True):
    """The card a day after its tap, recalled on `device`, or not with `know` false."""
    session.next_step(conn, sid)
    later = store.now() + timedelta(days=2)
    monkeypatch.setattr(store, "now", lambda: later)
    sid = session.start(conn, replaces=sid)
    step = session.next_step(conn, sid)
    assert step["type"] == "free"
    if know:
        out = session.submit(conn, sid, step["step_id"], "right", {"device": device})
    else:
        out = session.dont_know(conn, step["step_id"])
        other = due_card(conn, "Old?", "lesson")
        step = session.next_step(conn, sid)
        assert step["card_id"] == other
        session.submit(conn, sid, step["step_id"], "right", {"device": device})
    session.drain(options=True)
    assert out["reference"] == ANSWER


@pytest.mark.parametrize("know", [True, False])
def test_a_recall_on_the_web_does_not_free_the_phones_old_screen(
    conn, tapped, monkeypatch, know
):
    cid, sid, edit = tapped
    recall(conn, sid, monkeypatch, "web", know)
    assert edit(answer=RIGHT + " (LIFO)")[0] == 409  # the phone still shows the tap
    assert store.get_card(conn, cid)["answer"] == ANSWER


@pytest.mark.parametrize("know", [True, False])
def test_the_answer_can_be_edited_after_a_recall_on_the_phone(
    conn, tapped, monkeypatch, know
):
    cid, sid, edit = tapped
    recall(conn, sid, monkeypatch, "iPhone17,1", know)
    assert edit(answer="Items leave from the top.")[1]["reset"]
    assert store.get_card(conn, cid)["answer"] == "Items leave from the top."


def test_the_question_can_be_edited_after_a_tap(conn, tapped):
    code, out = tapped[2](prompt="Which item leaves a stack first?")
    assert code == 200 and out["reset"]
    assert store.get_card(conn, tapped[0])["answer"] == ANSWER


def test_an_answer_that_was_its_own_option_can_be_edited_after_the_tap(
    conn, options, call
):  # noqa: F811
    cid, sid = shown(conn, answer=RIGHT + ".")
    tap(conn, sid, RIGHT)
    assert call("POST", f"/cards/{cid}", {"answer": RIGHT + " (LIFO)"})[0] == 200


def test_an_agent_that_read_the_card_can_edit_its_answer_after_a_tap(
    conn, tapped, monkeypatch, call
):  # noqa: F811
    monkeypatch.setattr(mcp_server, "call", lambda *a: call(*a)[1])
    out = mcp_server.edit_card(tapped[0], answer="Items leave from the top.")
    assert out["reset"]
    assert store.get_card(conn, tapped[0])["answer"] == "Items leave from the top."
    for flag in ("yes", 1, None):
        assert tapped[2](answer="B", full_answer=flag)[0] == 400
    assert tapped[2](full_answer=True)[0] == 400  # nothing to edit
    assert tapped[2](answer="B", full_answer=False)[0] == 409


def test_a_wrong_tap_right_under_another_reading_passes(conn, options):
    """The existing multiple-choice rule: the question was at fault, not him."""
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    options.fake.other_reading = "'return' read as peek"
    aid = tap(conn, sid, next(o for o in step["options"] if o != RIGHT), step)
    fb = session.feedback(conn, aid)
    assert (fb["final"], fb["other_reading"]) == ("good", "'return' read as peek")
    assert session.next_step(conn, sid) is None  # no retry
    assert_as_if_new(conn, cid, aid, Rating.Good, next_day=True)


@pytest.mark.parametrize("field", ["prompt", "answer"])
@pytest.mark.parametrize("option", ["right", "wrong"])
def test_a_tap_on_wording_an_audit_replaced_does_not_count(
    conn, options, field, option
):
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    change = {field: "Which item does a queue return first?"}
    repair = {"id": cid, "action": "rewrite", "set": change}
    audit.apply(conn, {"repairs": [repair]})
    before = content(conn)
    assert session.next_step(conn, sid) == step
    wrong = next(o for o in step["options"] if o != RIGHT)
    tap(conn, sid, RIGHT if option == "right" else wrong, step)
    step = session.next_step(conn, sid)
    assert content(conn) == before  # no review of a question he wasn't asked
    assert (step["card_id"], step["type"]) == (cid, "free")
    assert step["prompt"] == store.get_card(conn, cid)["prompt"]


def left_unsent(conn, monkeypatch):
    """A pick on the phone, not sent, and its session idle: (card, session, step)."""
    cid, sid = shown(conn)
    step = session.next_step(conn, sid)
    assert step["type"] == "mc"
    later = store.now() + session.STALE_AFTER * 2
    monkeypatch.setattr(store, "now", lambda: later)
    return cid, sid, step


@pytest.mark.parametrize("given", [RIGHT, WRONG[0], None])
def test_an_unsent_pick_never_meets_the_recall_box(conn, options, monkeypatch, given):
    """The app keeps an unsent pick as the card's draft for the rest of its session."""
    cid, phone, step = left_unsent(conn, monkeypatch)
    web = session.start(conn)
    if given is None:
        store.edit_card(conn, cid, prompt="Which item leaves a stack first?")
    else:
        tap(conn, web, given)
        session.next_step(conn, web)
    session.end(conn, web)
    session.recover(conn)
    later = store.now() + timedelta(days=2)  # due again, or its retry is open
    monkeypatch.setattr(store, "now", lambda: later)
    with pytest.raises(LookupError):
        session.submit(conn, phone, step["step_id"], RIGHT)
    old = due_card(conn, "Old?", "lesson")
    got = session.next_step(conn, phone)
    assert got["card_id"] == old  # its other cards still come
    tap(conn, phone, "right", got)
    assert session.next_step(conn, phone) is None
    got = session.next_step(conn, session.start(conn, replaces=phone))
    assert (got["card_id"], got["type"]) == (cid, "free")  # no draft here


def test_an_unsent_pick_meets_the_same_options_again(conn, options, monkeypatch):
    cid, phone, step = left_unsent(conn, monkeypatch)
    session.recover(conn)
    with pytest.raises(LookupError):
        session.submit(conn, phone, step["step_id"], RIGHT)
    again = session.next_step(conn, phone)
    assert (again["card_id"], again["options"]) == (cid, step["options"])
    wrong = next(o for o in step["options"] if o != RIGHT)
    tap(conn, phone, wrong, again)  # sent, so the app drops the draft
    retry = session.next_step(conn, phone)
    assert (retry["card_id"], retry["type"]) == (cid, "free")


def test_a_repaired_question_waits_for_a_session_without_the_pick(
    conn, options, monkeypatch
):
    cid, phone, _ = left_unsent(conn, monkeypatch)
    web = session.start(conn)
    aid = tap(conn, web, WRONG[0], session.next_step(conn, web))
    with conn:
        conn.execute("UPDATE attempts SET settled = 1 WHERE id = ?", (aid,))
        session.queue_repair(conn, session._attempt(conn, aid), [cid])
    session.end(conn, web)
    session.recover(conn)
    assert session.next_step(conn, phone) is None
    got = session.next_step(conn, session.start(conn, replaces=phone))
    assert (got["card_id"], got["type"]) == (cid, "free")


def test_tap_times_do_not_count_as_recall_times(conn, options):
    old, sid = due_card(conn, "Old?", "lesson"), session.start(conn)
    step = session.next_step(conn, sid)
    assert step["card_id"] == old
    typed = {"rendered_at": 0.0, "submitted_at": 36.0}
    session.submit(conn, sid, step["step_id"], "right", typed)
    for n in range(3):
        new_card(conn, prompt=f"{PROMPT} {n}")
    for _ in range(3):
        assert session.next_step(conn, sid)["kind"] == "explain"
    session.drain(options=True)
    for _ in range(3):
        step = session.next_step(conn, sid)
        assert step["type"] == "mc"
        quick = {"rendered_at": 0.0, "submitted_at": 6.0}
        session.submit(conn, sid, step["step_id"], RIGHT, quick)
    session.drain(options=True)
    assert session.question_seconds(conn) == 36.0


def test_ending_a_terminal_session_does_not_wait_for_options(
    conn, options, monkeypatch
):
    options.go.clear()  # the model stalls
    new_card(conn)

    def answer(url):
        with store.connect(store.db_path_of(conn)) as other:
            sid = other.execute("SELECT max(id) FROM sessions").fetchone()[0]
            assert session.next_step(other, sid)["kind"] == "explain"
            session.end(other, sid)

    monkeypatch.setattr(cli.webbrowser, "open", answer)
    done = threading.Event()

    def review():
        with store.connect(store.db_path_of(conn)) as own:
            cli.review(own)
        done.set()

    threading.Thread(target=review, daemon=True).start()
    assert done.wait(10)
    assert not options.go.is_set() and options.calls == ["write"]


def test_options_never_land_on_another_card_with_a_reused_id(conn, options):
    options.go.clear()
    cid, sid = new_card(conn), session.start(conn)
    first = session.next_step(conn, sid)
    while not options.calls:  # the writer has read the card
        time.sleep(0.01)
    audit.apply(conn, {"repairs": [{"id": cid, "action": "delete"}]})
    # Its ids, freed, go to another card and the step that shows it.
    other = new_card(conn, prompt="What colour is copper?", answer="Reddish brown.")
    options.write = OSError("no options for this one")
    with conn:
        step = session._add_review(conn, sid, other, show=True)
    assert (other, step) == (cid, first["step_id"])
    options.write = {"right": RIGHT, "wrong": WRONG}
    options.go.set()
    session.drain(options=True)
    assert (
        conn.execute("SELECT tap FROM steps WHERE id = ?", (step,)).fetchone()[0]
        is None
    )


def test_a_card_made_exact_before_it_is_asked_is_asked_as_exact(conn, options):
    cid, sid = shown(conn)
    store.edit_card(conn, cid, kind="exact")
    assert session.next_step(conn, sid)["type"] == "exact"
