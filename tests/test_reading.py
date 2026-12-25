import json
import math
import random
import re
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fsrs import Card

from learn import books, checks, lessons, llm, reading, session, speech, store
from test_api import call as http, segment, wav  # noqa: F401  (http: test_api's server)
from test_books import CONTENT

TOKEN = re.compile(r"\{(ch|vol):")


@pytest.fixture
def book(conn):
    books.import_book(conn, CONTENT)
    return conn.execute("SELECT * FROM books").fetchone()


def section(conn, idx):
    return conn.execute(
        "SELECT id FROM book_sections WHERE idx = ?", (idx,)
    ).fetchone()[0]


def right(conn, step):
    """The right answer to a step: a multiple-choice card's option as shown, else a free
    answer the fake grader passes."""
    card = reading.shown(conn, store.get_card(conn, step["card_id"]))
    return card["answer"] if step["type"] == "mc" else "right"


def run(conn, sid, answer=right):
    """Serve and answer every step of a session; returns the steps, each with its role
    ("guesses" for the step showing guesses), its submit response as "fb", and as "ok"
    whether the serving rule held when it was served (rule_ok)."""
    steps = []
    while (step := session.next_step(conn, sid)) is not None:
        step["ok"] = rule_ok(conn, step)  # the serving rule, as served
        if step["kind"] == "question":
            step["role"] = reading.role(conn, step["card_id"])
            step["fb"] = session.submit(conn, sid, step["step_id"], answer(conn, step))
            session.drain()
        else:
            step["role"] = step["kind"]
        steps.append(step)
    return steps


def logs(conn):
    return conn.execute("SELECT count(*) FROM review_logs").fetchone()[0]


def test_bookmark_passes_sections_and_moving_back_undoes_nothing(conn, book):
    view = reading.view(conn, book["id"])
    assert (view["bookmark"], view["bookmark_label"], view["chapters"]) == (0, None, 61)
    assert not any(s["passed"] for s in view["sections"])
    assert view["sections"][4]["label"] == "Vol. II, ch. 1 to Vol. II, ch. 6"

    view = reading.move_bookmark(conn, book["id"], 5)
    assert view["passed"] == [] and view["bookmark_label"] == "Vol. I, ch. 5"
    view = reading.move_bookmark(conn, book["id"], 6)  # onto section 1's last chapter
    assert view["passed"] == [section(conn, 0)]
    assert [s["passed"] for s in view["sections"][:2]] == [True, False]
    # No summary yet: it paraphrases cards he hasn't answered (see the summary test).
    assert (
        view["sections"][0]["summary"] is None
        and view["sections"][1]["summary"] is None
    )

    view = reading.move_bookmark(conn, book["id"], 2)  # back: section 1 stays passed
    assert view["bookmark"] == 2 and view["passed"] == []
    assert view["sections"][0]["passed"] and not view["sections"][0]["joined"]
    view = reading.move_bookmark(conn, book["id"], 6)
    assert view["passed"] == []  # passed once only
    with pytest.raises(ValueError):
        reading.move_bookmark(conn, book["id"], 62)


def test_section_break_serves_its_parts_in_order(conn, book, fake):
    # Before reading section 1: its guess questions, answers held.
    sid = session.start(conn, section=section(conn, 0))
    opener = run(conn, sid, lambda conn, step: "my guess")
    assert [s["role"] for s in opener] == ["preview"] * 4
    assert {s["book"] for s in opener} == {
        "Pride and Prejudice"
    }  # its header's context
    assert all(
        s["held"] and s["guess"] and s["fb"]["reference"] is None for s in opener
    )
    assert session.feedback(conn, opener[0]["fb"]["attempt_id"])["reference"] is None
    session.end(conn, sid)

    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    steps = run(conn, sid)
    roles = [s["role"] for s in steps]
    # Finish-the-line first: recall answers and guesses may paraphrase a line's ending.
    # darcy-dances-assembly sets the scene of line_who-tolerable, so it waits for the who
    # cards, and the guesses, whose answers may give a recall card away, wait for it.
    assert roles == (
        ["line_finish"] * 3
        + ["recall"] * 2
        + ["line_who"] * 3
        + ["recall"]
        + ["guesses"]
        + ["line_why"] * 3
        + ["concept"] * 2
        + ["words"]
        + ["preview"] * 4
    )
    assert order_ok(conn, steps)
    assert steps[8]["prompt"] == "Whom does Darcy dance with at the Meryton assembly?"
    # Free recall only, never a pick; prose in his copy's numbering.
    recall = steps[3:5] + steps[8:9]
    assert all(s["type"] == "free" for s in recall)
    assert any(s["prompt"].startswith("By the end of Vol. I, ch. 6,") for s in recall)
    assert not any(re.search(r"\{(ch|vol):", json.dumps(s)) for s in steps)
    # His guesses for section 1, beside their answers, rendered and not scheduled.
    guesses = steps[9]["guesses"]
    assert len(guesses) == 4 and all(
        g["guess"] == "my guess" and g["answer"] for g in guesses
    )
    assert session.feedback(conn, opener[0]["fb"]["attempt_id"])["reference"]
    # Key lines and concepts quizzed straight away: the answer comes back with each attempt.
    quiz = [s for s in steps if s["role"] in reading.ORDER]
    assert all(s["fb"]["reference"] for s in quiz)
    assert all(not s["held"] for s in quiz)
    # Then section 2's guess questions: free text accepted, answers held until it's passed.
    nxt = steps[-4:]
    assert all(
        s["held"]
        and s["fb"]
        == {
            "attempt_id": s["fb"]["attempt_id"],
            "reference": None,
            "explanation": "",
            "held": True,
        }
        for s in nxt
    )
    assert [s["type"] for s in nxt] == ["free"] * 4
    # Guesses are never scheduled; everything else graduated through the lesson path.
    previews = conn.execute(
        "SELECT count(*) FROM book_cards b JOIN cards c ON c.id ="
        " b.card_id WHERE b.role = 'preview' AND c.fsrs_card IS NOT NULL"
    ).fetchone()[0]
    assert previews == 0
    assert conn.execute(
        "SELECT count(*), min(origin), max(origin) FROM review_logs"
    ).fetchone()[:] == (3 + 9 + 2, "lesson", "lesson")
    # A finished break's multiple-choice recall cards join reviews, due now with no review log.
    assert (
        conn.execute(
            "SELECT count(*) FROM passed_sections WHERE finished_at IS NOT NULL"
        ).fetchone()[0]
        == 1
    )
    mc = conn.execute(
        "SELECT c.fsrs_card IS NOT NULL, c.due <= ? FROM book_cards b JOIN cards"
        " c ON c.id = b.card_id WHERE b.role = 'recall' AND c.kind = 'mc' AND"
        " b.section_id = ?",
        (store.now().isoformat(), section(conn, 0)),
    ).fetchall()
    assert [tuple(r) for r in mc] == [(1, 1)] * 3
    # Nothing is left: a second break for it serves nothing.
    assert not reading.view(conn, book["id"])["sections"][0]["break"]
    assert (
        session.next_step(conn, session.start(conn, section=section(conn, 0))) is None
    )


def test_a_section_ahead_of_the_bookmark_has_no_break(conn, book):
    with pytest.raises(LookupError):
        session.start(conn, section=section(conn, 1))
    reading.move_bookmark(
        conn, book["id"], 6
    )  # section 2's guesses come with 1's break
    with pytest.raises(LookupError):
        session.start(conn, section=section(conn, 1))
    with pytest.raises(KeyError):
        session.start(conn, section=999)


def test_a_started_break_runs_past_the_daily_caps(conn, book, fake, monkeypatch):
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    first = session.next_step(conn, sid)  # started: its first card is served
    monkeypatch.setattr(session, "BUDGET_START", 0)
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 0)
    session.submit(conn, sid, first["step_id"], right(conn, first))
    session.drain()
    steps = [first] + run(conn, sid)
    assert (
        len(
            [
                s
                for s in steps
                if reading.role(conn, s.get("card_id")) not in (None, "preview")
            ]
        )
        == 14
    )
    assert (
        conn.execute(
            "SELECT count(*) FROM review_logs WHERE origin = 'lesson'"
        ).fetchone()[0]
        == 14
    )


def test_a_break_waits_while_a_lesson_has_todays_new_cards(
    conn, book, fake, monkeypatch
):
    lessons.create(conn, "t")  # a lesson that can serve today: its cards come first
    view = reading.move_bookmark(conn, book["id"], 6)
    s = view["sections"][0]
    # Both fit today's budget: the break opens once the lesson is done.
    assert s["break"] and s["opens"] == "later"
    assert s["budget"]["forecast"]["minutes"] <= s["budget"]["minutes"] == 15
    sid = session.start(conn, section=section(conn, 0))
    assert (
        session.next_step(conn, sid) is None and logs(conn) == 0
    )  # nothing new from it
    # The lesson started fits, as started lessons always do, but not the break after it.
    monkeypatch.setattr(session, "BUDGET_START", s["budget"]["forecast"]["minutes"] - 1)
    session.next_step(conn, session.start(conn))
    s = reading.view(conn, book["id"])["sections"][0]
    assert (
        s["opens"] == "tomorrow"
        and s["budget"]["forecast"]["minutes"] > s["budget"]["minutes"]
    )


def test_a_break_waiting_later_counts_every_lesson_that_serves_first(
    conn, book, fake, monkeypatch
):
    monkeypatch.setattr(
        checks, "NEAR_DUPLICATE", 1.01
    )  # the fake writes the same lesson twice
    first, second = lessons.create(conn, "t"), lessons.create(conn, "u")
    reading.move_bookmark(conn, book["id"], 6)
    new = [session._new_cards(conn, lid) for lid in (first, second)]
    own = conn.execute(
        "SELECT count(*) FROM book_cards WHERE section_id = ? AND role != 'preview'",
        (section(conn, 0),),
    ).fetchone()[0]  # the break's cards
    s = reading.view(conn, book["id"])["sections"][0]
    assert s["opens"] == "later"
    assert (
        s["budget"]["forecast"]["minutes"]
        == session.forecast(conn, sum(new) + own)["minutes"]
    )
    # A budget the first lesson fits and the second, after it, doesn't: the break's turn
    # comes after the first, and it is weighed with only the first's cards.
    budget = math.ceil(session.forecast(conn, new[0])["exact"])
    monkeypatch.setattr(session, "BUDGET_START", budget)
    assert (
        session.fits(conn, new[0])["fits"] and not session.fits(conn, sum(new))["fits"]
    )
    s = reading.view(conn, book["id"])["sections"][0]
    assert s["opens"] == "tomorrow"
    assert (
        s["budget"]["forecast"]["minutes"]
        == session.forecast(conn, new[0] + own)["minutes"]
    )


def test_a_break_waits_while_its_cards_would_pass_the_budget(
    conn, book, fake, monkeypatch
):
    view = reading.move_bookmark(conn, book["id"], 6)
    assert view["sections"][0]["opens"] == "now" and "budget" not in view["sections"][0]
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert (
        len([s for s in steps if s["role"] not in ("preview", "words", "guesses")])
        == 14
    )
    # The budget lessons use: with no room, the next section's break and a new lesson wait.
    monkeypatch.setattr(session, "BUDGET_START", 0)
    reading.move_bookmark(conn, book["id"], view["sections"][1]["last_ch"])
    assert reading.view(conn, book["id"])["sections"][1]["opens"] == "tomorrow"
    s = reading.view(conn, book["id"])["sections"][1]
    assert s["budget"]["minutes"] == 0 < s["budget"]["forecast"]["minutes"]
    assert set(s["budget"]) == {"minutes", "reason", "forecast"}
    sid = session.start(conn, section=section(conn, 1))
    assert session.next_step(conn, sid) is None
    lessons.create(conn, "t")
    assert session.lesson_ahead(conn)[1] is False
    monkeypatch.setattr(
        session, "BUDGET_START", 15
    )  # room again: the lesson comes first
    assert session.lesson_ahead(conn)[1] is True
    assert reading.view(conn, book["id"])["sections"][1]["opens"] == "later"


def test_a_missed_card_is_retried_within_the_break(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    missed = []

    def miss_first(conn, step):
        if not missed:
            missed.append(step["card_id"])
            return "no idea"
        return right(conn, step)

    steps = run(conn, session.start(conn, section=section(conn, 0)), miss_first)
    asked = [s.get("card_id") for s in steps if "card_id" in s]
    assert (
        asked.count(missed[0]) == 2
        and asked.index(missed[0], 1) >= 1 + session.RETRY_GAP
    )
    assert store.get_card(conn, missed[0])["fsrs_card"]


def order_ok(conn, steps):
    """Every card these steps ask that another of them reveals comes before it (the
    reveals graph in the DB)."""
    first = {}
    for i, s in enumerate(steps):
        first.setdefault(s.get("card_id"), i)
    pairs = [
        (first[a], first[b])
        for a, b in books.reveals(conn)
        if a in first and b in first
    ]
    return pairs and all(b < a for a, b in pairs)


def test_joining_mid_book_makes_earlier_sections_due_without_review_logs(
    conn, book, fake
):
    view = reading.move_bookmark(
        conn, book["id"], 30
    )  # first move: five sections passed
    assert view["passed"] == [section(conn, i) for i in range(5)]
    assert all(s["joined"] for s in view["sections"][:5])
    assert logs(conn) == 0
    due = conn.execute(
        "SELECT b.role, c.kind, c.due IS NOT NULL AS due FROM book_cards b"
        " JOIN cards c ON c.id = b.card_id JOIN book_sections s ON s.id ="
        " b.section_id WHERE s.idx < 5"
    ).fetchall()
    # Recall (free and multiple choice), key lines and concepts; never the guesses.
    assert all(r["due"] == (r["role"] in reading.ORDER) for r in due)
    assert (
        sum(r["due"] for r in due) == 12 + 15 + 44 + 10
    )  # 44: never-ridicule has no who card
    assert (
        conn.execute("SELECT count(*) FROM cards WHERE due IS NOT NULL").fetchone()[0]
        == 81
    )
    assert (
        conn.execute(
            "SELECT count(*) FROM passed_sections WHERE finished_at IS NOT NULL"
        ).fetchone()[0]
        == 0
    )  # joined: no break to finish
    # No breaks for them; the section he reads next offers its own guesses instead.
    assert [s["break"] for s in view["sections"]] == [False] * 5 + [True] + [False] * 5
    with pytest.raises(LookupError):
        session.start(conn, section=section(conn, 4))
    steps = run(conn, session.start(conn, section=section(conn, 5)))
    assert [s["role"] for s in steps] == ["preview"] * 4 and all(
        s["held"] for s in steps
    )
    # Their cards come up as ordinary reviews, each key line's finish card first.
    reviews = run(conn, session.start(conn))
    assert len(reviews) == 81 and not any(s["lesson"] or s["guess"] for s in reviews)
    assert order_ok(conn, reviews)
    assert conn.execute("SELECT count(*), min(origin) FROM review_logs").fetchone()[
        :
    ] == (81, "review")


def test_a_joined_section_offers_no_break_even_with_guesses_made(conn, book, fake):
    run(conn, session.start(conn, section=section(conn, 0)), lambda c, s: "a guess")
    view = reading.move_bookmark(conn, book["id"], 30)
    assert view["sections"][0]["joined"] and not view["sections"][0]["break"]
    with pytest.raises(LookupError):
        session.start(conn, section=section(conn, 0))


@pytest.mark.parametrize("first", [0, 3])
def test_a_join_survives_earlier_moves_that_passed_nothing(conn, book, first):
    reading.move_bookmark(conn, book["id"], first)
    view = reading.move_bookmark(conn, book["id"], 30)
    assert [s["joined"] for s in view["sections"][:5]] == [True] * 5
    assert (
        logs(conn) == 0
        and conn.execute("SELECT count(*) FROM cards WHERE due IS NOT NULL").fetchone()[
            0
        ]
        == 81
    )


def test_passing_one_section_first_rules_out_a_join(conn, book):
    reading.move_bookmark(conn, book["id"], 6)
    view = reading.move_bookmark(conn, book["id"], 30)
    assert view["passed"] == [section(conn, i) for i in range(1, 5)]
    assert not any(s["joined"] for s in view["sections"])
    assert (
        conn.execute("SELECT count(*) FROM cards WHERE due IS NOT NULL").fetchone()[0]
        == 0
    )
    assert [s["break"] for s in view["sections"]] == [True] * 5 + [False] * 6


def test_bookmark_moves_at_once_pass_each_section_once(conn, book):
    gate = threading.Barrier(8)
    errors = []

    def move(ch):
        c = store.connect()
        try:
            gate.wait()
            reading.move_bookmark(c, book["id"], ch)
        except Exception as e:
            errors.append(e)
        finally:
            c.close()

    threads = [threading.Thread(target=move, args=(ch,)) for ch in (12, 30) * 4]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert conn.execute("SELECT count(*) FROM passed_sections").fetchone()[0] == 5


def line(conn, key="truth-universally"):
    return [
        conn.execute(
            "SELECT card_id FROM book_cards WHERE quote_key = ? AND role = ?", (key, r)
        ).fetchone()[0]
        for r in ("line_finish", "line_who", "line_why")
    ]


def set_due(conn, when, *ids):
    conn.execute(
        f"UPDATE cards SET due = ? WHERE id IN ({','.join('?' * len(ids))})",
        (when.isoformat(), *ids),
    )
    conn.commit()


def test_a_revealing_card_waits_until_its_finish_card_is_answered_since_due(
    conn, book, fake, monkeypatch
):
    """Down to the minute, not by calendar day: finish due 10:00, who-says-it due 09:30."""
    clock = [datetime(2026, 10, 20, 9, 0, tzinfo=timezone.utc) - timedelta(days=3)]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    run(conn, session.start(conn, section=section(conn, 0)))
    run(conn, session.start(conn))  # the multiple-choice recall cards, out of the way
    finish, who, why = line(conn)
    day = datetime(2026, 10, 20, tzinfo=timezone.utc)
    conn.execute(
        "UPDATE cards SET due = ? WHERE due IS NOT NULL",  # only this line comes up
        ((day + timedelta(days=365)).isoformat(),),
    )
    set_due(conn, day.replace(hour=10), finish)
    set_due(conn, day.replace(hour=9, minute=30), who)
    set_due(conn, day.replace(hour=10, minute=30), why)
    clock[0] = day.replace(
        hour=9, minute=45
    )  # who is due; its line's finish card is not
    assert who not in reading.held_back(
        conn
    )  # answered at the break, not due again yet
    clock[0] = day.replace(
        hour=10, minute=10
    )  # now both are: the finish card goes first
    assert {who, why} <= reading.held_back(conn)
    sid = session.start(conn)
    step = session.next_step(conn, sid)
    assert step["card_id"] == finish
    session.submit(conn, sid, step["step_id"], "right")
    assert books.revealed_by(conn, who) == {finish}
    assert who not in reading.held_back(conn)  # answered, even before grading
    session.drain()
    step = session.next_step(conn, sid)
    assert step["card_id"] == who
    session.submit(conn, sid, step["step_id"], right(conn, step))  # why reveals it too
    session.drain()
    # Why-it-matters comes due at 10:30, after the cards it reveals were answered: it may
    # follow.
    assert books.revealed_by(conn, why) <= {finish, who}
    clock[0] = day.replace(hour=10, minute=40)
    assert why not in reading.held_back(conn)
    # The next time the finish card comes due, both wait for it again.
    later = datetime.fromisoformat(store.get_card(conn, finish)["due"])
    set_due(conn, later - timedelta(minutes=5), why)
    clock[0] = later + timedelta(minutes=1)
    assert why in reading.held_back(conn)


def test_a_break_resumed_days_later_asks_due_finish_cards_first(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["role"] != "line_who":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.end(conn, sid)  # quit with the finish cards graduated, who and why unasked
    clock[0] += timedelta(days=30)  # every finish card is due again
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    roles = [s["role"] for s in steps]
    assert roles[:3] == ["line_finish"] * 3 and all(
        s["fb"]["reference"] for s in steps[:3]
    )
    assert order_ok(conn, steps)
    assert roles.count("line_who") == roles.count("line_why") == 3


def test_a_finish_card_open_in_another_break_holds_its_line(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    a, b = (session.start(conn, section=section(conn, 0)) for _ in range(2))
    first = session.next_step(conn, a)  # a finish card, shown in a and not yet answered
    assert first["role"] == "line_finish"
    revealing = {
        card for card, finish in reading.reveals(conn) if finish == first["card_id"]
    }
    steps = run(conn, b)
    served = [s.get("card_id") for s in steps]
    assert len(served) >= 10 and revealing.isdisjoint(served)
    # Its held cards are unfinished: no words step yet, nor the next section's guesses.
    assert not {"words", "preview"} & {s["role"] for s in steps}
    session.submit(conn, a, first["step_id"], "right")
    session.drain()
    session.end(conn, a)  # its grade applies once it is moved on from
    session.recover(conn)
    steps = run(conn, b)
    assert [s["role"] for s in steps][-5:] == ["words"] + ["preview"] * 4
    assert {s.get("card_id") for s in steps[:-5]} == revealing


def test_normal_sessions_never_serve_or_count_book_steps(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    step = session.next_step(conn, sid)
    session.submit(conn, sid, step["step_id"], "no idea")  # a miss: a retry waits
    session.drain()
    step = session.next_step(
        conn, sid
    )  # moved on; this one is left open, the break live
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND served_at IS NULL"
        ).fetchone()[0]
        == 1
    )
    assert session.estimate(conn) == {"review_minutes": 0, "lesson_minutes": 0}
    assert session.lesson_bar(conn) is None and session.lesson_ahead(conn) == (
        None,
        False,
    )
    assert session._reviews_served_today(conn) == 0
    assert session.next_step(conn, session.start(conn)) is None
    # The break picks up where it stopped, its retry included.
    session.end(conn, sid)
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert [s["role"] for s in steps][:3] == ["line_finish"] * 3 and steps[0]["retry"]
    assert not reading.view(conn, book["id"])["sections"][0]["break"]


def miss_last_and_end(conn, book, idx, slow=False, monkeypatch=None):
    """Run section `idx`'s break, miss its last card and quit right after answering.
    `slow`: the grade arrives only after the break has ended. Returns the missed card."""
    sid = session.start(conn, section=section(conn, idx))
    while True:
        step = session.next_step(conn, sid)
        if (
            step["kind"] == "question"
            and reading.role(conn, step["card_id"]) != "preview"
            and not reading._to_ask(conn, section(conn, idx), reading.ORDER, sid)
        ):
            break  # the section's own last card
        if step["kind"] == "question":
            session.submit(conn, sid, step["step_id"], right(conn, step))
            session.drain()
    if slow:
        gate = threading.Event()
        graded = llm.ask
        monkeypatch.setattr(
            llm, "ask", lambda p, search=False: gate.wait() and graded(p)
        )
    session.submit(conn, sid, step["step_id"], "no idea")
    session.end(conn, sid)
    if slow:
        gate.set()
    session.drain()
    return step["card_id"]


@pytest.mark.parametrize("slow", [False, True])
def test_a_card_missed_at_the_end_of_a_break_is_never_lost(
    conn, book, fake, monkeypatch, slow
):
    reading.move_bookmark(conn, book["id"], 6)
    reading.move_bookmark(
        conn, book["id"], 61
    )  # not a join: section 1 was passed first
    missed = miss_last_and_end(
        conn, book, 10, slow, monkeypatch
    )  # the book's last section
    session.recover(conn)  # the grade applies: a retry waits in the ended break
    assert reading.role(conn, missed) == "concept"
    assert store.get_card(conn, missed)["fsrs_card"] is None
    assert reading.view(conn, book["id"])["sections"][10]["break"]  # still offered
    assert session.estimate(conn)["review_minutes"] > 0
    # A normal session picks it up once the break is over, and it graduates there.
    steps = run(conn, session.start(conn))
    assert steps[0]["card_id"] == missed and steps[0]["retry"]
    assert store.get_card(conn, missed)["fsrs_card"]
    # That finished the break: its multiple-choice recall cards followed as reviews.
    assert [(s["role"], s["type"]) for s in steps[1:]] == [("recall", "mc")] * 3
    # Its words step never came up: the break stays offered for it alone.
    assert reading.view(conn, book["id"])["sections"][10]["break"]
    assert [
        s["role"] for s in run(conn, session.start(conn, section=section(conn, 10)))
    ] == ["words"]
    assert not reading.view(conn, book["id"])["sections"][10]["break"]
    assert conn.execute(
        "SELECT finished_at IS NOT NULL FROM passed_sections WHERE section_id = ?",
        (section(conn, 10),),
    ).fetchone()[0]


def test_a_card_missed_then_quit_comes_back_in_the_next_break(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    missed = miss_last_and_end(conn, book, 0)
    session.recover(conn)
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert steps[0]["card_id"] == missed and steps[0]["retry"]
    assert store.get_card(conn, missed)["fsrs_card"]


def test_two_live_breaks_never_serve_the_same_card(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    a, b = (session.start(conn, section=section(conn, 0)) for _ in range(2))
    seen = []
    for _ in range(5):
        for sid in (a, b):
            step = session.next_step(conn, sid)
            seen.append(step["card_id"])
            session.submit(conn, sid, step["step_id"], right(conn, step))
            session.drain()
    assert len(seen) == len(set(seen)) == 10
    for sid in (a, b):
        session.next_step(conn, sid)  # moving on applies the last grades
    assert conn.execute("SELECT count(*) FROM review_logs").fetchone()[0] == 10


def test_guesses_left_unseen_by_a_killed_app_are_shown_again(conn, book, fake):
    run(conn, session.start(conn, section=section(conn, 0)), lambda c, s: "a guess")
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["kind"] != "guesses":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    # The app dies with the guesses on screen; the next launch replaces the session.
    sid = session.start(conn, replaces=sid, section=section(conn, 0))
    step = session.next_step(conn, sid)
    assert step["kind"] == "guesses" and len(step["guesses"]) == 4
    assert session.next_step(conn, sid)["role"] == "line_why"  # moving on: seen
    sid = session.start(conn, replaces=sid, section=section(conn, 0))
    assert session.next_step(conn, sid)["role"] == "line_why"


def test_dont_get_it_on_a_guess_never_sends_its_held_answer(
    conn, book, fake, monkeypatch
):
    sid = session.start(conn, section=section(conn, 0))
    step = session.next_step(conn, sid)
    answer = store.get_card(conn, step["card_id"])["answer"]
    # Before guessing: reworded, answer unsent.
    lessons.confused(conn, step["step_id"], reason="unclear")
    assert fake.prompts[-2].startswith("Reword this practice question once")
    assert answer not in fake.prompts[-2] and "Reference answer" not in fake.prompts[-2]
    assert lessons.NO_GIVEAWAY in fake.prompts[-2]  # the guard still applies
    # A reply that guesses the answer anyway is filtered out, as for any question.
    monkeypatch.setattr(
        llm, "ask", lambda p, search=False: ({"rewrite": answer}, "stub")
    )
    with pytest.raises(LookupError, match=lessons.GAVE_AWAY):
        lessons.confused(conn, step["step_id"], reason="unclear")
    monkeypatch.setattr(llm, "ask", fake)
    with pytest.raises(ValueError):  # a guess isn't scored: not knowing it is no miss
        session.dont_know(conn, step["step_id"])
    with pytest.raises(
        LookupError
    ):  # a case built on it could hand him the held answer
        lessons.confused(conn, step["step_id"], reason="obvious")
    session.submit(conn, sid, step["step_id"], "a guess")
    with pytest.raises(
        LookupError, match="finish the section"
    ):  # guessed, answer still held
        lessons.confused(conn, step["step_id"], reason="obvious")
    with pytest.raises(LookupError):  # after guessing, while the section is unread
        lessons.confused(conn, step["step_id"], reason="unknown")
    assert not any(answer in p for p in fake.prompts)
    reading.move_bookmark(conn, book["id"], 6)  # read: now it can be explained
    lessons.confused(conn, step["step_id"], reason="unknown")
    assert fake.prompts[-1].startswith("Explain the answer to this practice question")
    assert answer in fake.prompts[-1] and "a guess before reading" in fake.prompts[-1]


def test_a_taken_back_step_gives_nothing_away(http, conn, book, fake, monkeypatch):
    """A held guess left open, its session replaced: recovery takes its step back with no
    session, so it no longer reads as held. A late "I don't get this" on it is refused like
    a late submit, and sends nothing. A late spoken answer is written out, since the phone
    may still show the question, but Whisper gets no prompt that could steer it to the
    held answer."""
    heard = []
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: heard.append(prompt) or [segment(" a guess")],
    )
    sid = session.start(conn, section=section(conn, 0))
    step = session.next_step(conn, sid)
    assert step["held"]
    session.start(conn, replaces=sid)
    row = conn.execute(
        "SELECT * FROM steps WHERE id = ?", (step["step_id"],)
    ).fetchone()
    assert row["session_id"] is None and row["served_at"] is None and row["done_at"]
    sent = len(fake.prompts)
    for _ in range(2):
        assert http("POST", f"/steps/{step['step_id']}/confusing", {})[0] == 409
        assert http(
            "POST",
            f"/steps/{step['step_id']}/transcribe",
            wav(2.0),
            {"Content-Type": "audio/wav"},
        ) == (200, {"text": "a guess"})
    assert heard == ["", ""]
    with pytest.raises(LookupError):
        session.submit(conn, sid, step["step_id"], "a guess")
    assert len(fake.prompts) == sent
    assert conn.execute("SELECT count(*) FROM rewrite_flags").fetchone()[0] == 0


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
def test_simulated_reading_never_reveals_a_line_before_its_finish_card(
    conn, book, fake, monkeypatch, seed
):
    """Two months of reading: the bookmark moves on every few days, breaks and normal
    sessions run at random times of day, and 30% of answers miss. Whenever a card
    revealing a key line is served, that line's finish card has been answered since it
    last came due."""
    rng = random.Random(seed)
    clock = [datetime(2026, 10, 20, tzinfo=timezone.utc)]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    revealers = {card for card, _ in books.reveals(conn)}
    revealed = []

    def answer(conn, step):
        if step["card_id"] in revealers:
            assert rule_ok(conn, step), "served before a card it reveals was answered"
            revealed.append(step["card_id"])
        return "no idea" if rng.random() < 0.3 else right(conn, step)

    start, ch = clock[0], 0
    for day in range(60):
        hours = sorted(rng.uniform(6, 23) for _ in range(rng.randint(1, 3)))
        for hour in hours:
            clock[0] = start + timedelta(days=day, hours=hour)
            if day % 4 == 0 and hour == hours[0] and ch < 30:  # read on, take the break
                ch += 6
                passed = reading.move_bookmark(conn, book["id"], ch)["passed"]
                for sec in passed:
                    run(conn, session.start(conn, section=sec), answer)
            run(conn, session.start(conn), answer)
    assert len(revealed) > 60  # breaks and reviews did bring the lines back


def rule_ok(conn, step) -> bool:
    """The serving rule, checked from outside on a step just served: a card only once every
    card it reveals has been answered since it last came due. A multiple-choice recall card
    not yet in reviews, which its break never asks, holds nothing. A guess question's
    answer, not its question, waits: the guesses step showing it."""
    if step.get("kind") == "guesses":
        cards = {
            r[0]
            for r in conn.execute(
                "SELECT card_id FROM book_cards WHERE role = 'preview' AND section_id = ?",
                (reading.section_of(conn, step["session_id"]),),
            )
        }
    else:
        cards = {step.get("card_id")} - {
            r[0]
            for r in conn.execute(
                "SELECT card_id FROM book_cards WHERE role = 'preview'"
            )
        }
    for card, other in books.reveals(conn):
        if card not in cards:
            continue
        f = store.get_card(conn, other)
        if (
            reading.role(conn, other) == "recall"
            and f["kind"] == "mc"
            and not f["fsrs_card"]
        ):
            continue
        got = [
            r[0]
            for r in conn.execute(
                "SELECT received_at FROM attempts WHERE card_id = ?", (other,)
            )
        ]
        if not (
            got
            and (
                f["due"] is None
                or f["due"] > store.now().isoformat()
                or max(got) >= f["due"]
            )
        ):
            return False
    return True


def test_a_missed_reveal_retried_days_later_waits_for_its_finish_card(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["role"] != "line_who":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.submit(conn, sid, step["step_id"], "no idea")  # the first who card, missed
    session.drain()
    session.end(conn, sid)
    missed = step["card_id"]
    clock[0] += timedelta(days=30)  # its finish card is due again; its retry waits
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert all(s["ok"] for s in steps)
    assert steps[0]["role"] == "line_finish"
    retry = next(s for s in steps if s.get("card_id") == missed)
    asked = [s.get("card_id") for s in steps]
    assert retry["retry"] and all(
        steps.index(retry) > asked.index(other)
        for other in books.revealed_by(conn, missed)
    )
    assert store.get_card(conn, missed)["fsrs_card"]  # served in the end, not stranded


def test_a_review_retry_at_the_daily_cap_waits_for_its_finish_card(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 30)  # a join: every line is due
    revealers = {card for card, _ in books.reveals(conn)}
    sid = session.start(conn)
    while (step := session.next_step(conn, sid))["card_id"] not in revealers:
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.submit(conn, sid, step["step_id"], "no idea")  # a who or why card, missed
    session.drain()
    session.end(conn, sid)
    clock[0] += timedelta(days=60)  # its finish card is due again
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 0)  # at the cap: retries only
    assert session.next_step(conn, session.start(conn)) is None
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 100)
    steps = run(conn, session.start(conn))
    assert all(s["ok"] for s in steps)
    assert any(s["card_id"] == step["card_id"] and s["retry"] for s in steps)


def test_a_break_waits_its_turn_for_another_live_breaks_retry(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    a, b = (session.start(conn, section=section(conn, 0)) for _ in range(2))
    step = session.next_step(conn, a)
    session.submit(conn, a, step["step_id"], "no idea")
    session.drain()
    session.next_step(conn, a)  # moved on: the retry waits RETRY_GAP cards in a
    taken = session.next_step(conn, b)
    assert not taken["retry"] and taken["card_id"] != step["card_id"]
    session.end(conn, a)  # once a has ended, b may take it
    session.submit(conn, b, taken["step_id"], right(conn, taken))
    session.drain()
    nxt = session.next_step(conn, b)
    assert nxt["retry"] and nxt["card_id"] == step["card_id"]


def test_a_break_stays_offered_while_its_finish_card_hides_in_a_review_retry(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    run(conn, session.start(conn, section=section(conn, 0)))
    clock[0] += timedelta(days=30)
    finish, who, why = line(conn)
    # Who and why not yet asked; the finish card due again, with a retry of it waiting in
    # a normal session that ended.
    conn.execute(
        "UPDATE cards SET fsrs_card = NULL, due = NULL WHERE id IN (?,?)", (who, why)
    )
    conn.execute("UPDATE passed_sections SET finished_at = NULL")
    set_due(conn, store.now() - timedelta(hours=1), finish)
    normal = session.start(conn)
    conn.execute(
        "INSERT INTO steps (session_id, kind, card_id, retry, queued_at_serial)"
        " VALUES (?, 'question', ?, 1, 0)",
        (normal, finish),
    )
    conn.commit()
    session.end(conn, normal)
    assert {who, why} <= reading.held_back(conn)
    assert reading.view(conn, book["id"])["sections"][0]["break"]
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    assert [s.get("card_id") for s in steps][:3] == [finish, who, why]
    assert all(s["ok"] for s in steps)


def test_editing_a_book_card_as_shown_keeps_its_tokens(http, conn, book):
    card = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()
    shown = (
        "By the end of Vol. I, ch. 6, what about Elizabeth has Darcy started to notice?"
    )
    store.record_review(conn, card["id"], session.Rating.Good, "")
    status, out = http("POST", f"/cards/{card['id']}", {"prompt": shown})  # unchanged
    assert status == 200 and out == {
        "card_id": card["id"],
        "version": 1,
        "reset": False,
    }
    status, out = http(
        "POST", f"/cards/{card['id']}", {"prompt": shown, "explanation": "Eyes."}
    )
    assert status == 200 and out["reset"] is False
    now = store.get_card(conn, card["id"])
    assert now["prompt"] == card["prompt"] and now["explanation"] == "Eyes."
    assert now["fsrs_card"]  # its schedule kept
    status, out = http(
        "POST", f"/cards/{card['id']}", {"prompt": shown + " Name one thing."}
    )
    assert out["reset"] is True


def test_a_book_card_reads_back_as_shown(http, conn, book):
    """GET /cards and GET /cards/{id} give a book card's text as he sees it, which is what
    POST /cards/{id} takes: sent back unchanged, it is no edit."""
    card = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()
    shown = (
        "By the end of Vol. I, ch. 6, what about Elizabeth has Darcy started to notice?"
    )
    one = http("GET", f"/cards/{card['id']}")[1]
    cards = http("GET", "/cards?limit=1000")[1]["cards"]
    assert one["prompt"] == shown and [
        c for c in cards if c["card_id"] == card["id"]
    ] == [one]
    assert not any(TOKEN.search(json.dumps(c)) for c in cards)
    status, out = http(
        "POST", f"/cards/{card['id']}", {f: one[f] for f in ("prompt", "answer")}
    )
    assert status == 200 and out == {
        "card_id": card["id"],
        "version": 1,
        "reset": False,
    }


def test_a_held_guess_reads_back_as_held(http, conn, book, fake):
    """A guess resent after a lost reply reads GET /attempts/{id}: it says the answer is
    still held, as the submit reply did, so the page keeps spoiling terms plain."""
    sid = session.start(conn, section=section(conn, 0))
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], "my guess")["attempt_id"]
    out = http("GET", f"/attempts/{aid}")[1]
    assert out["held"] is True and out["reference"] is None
    session.end(conn, sid)
    reading.move_bookmark(conn, book["id"], 6)  # its section passed: the answer shows
    out = http("GET", f"/attempts/{aid}")[1]
    assert out["held"] is False and out["reference"]


@pytest.mark.parametrize("seed", range(1, 7))
def test_harsh_simulation_keeps_the_rule_and_strands_nothing(
    conn, book, fake, monkeypatch, seed
):
    """70 days of messy reading: sessions at any hour (crossing midnight), 30% misses,
    breaks quit midway (ended or abandoned), apps killed with a question open, 5% grade
    overrides, daily caps of 100, 100, 8 or 3, and every offered break resumed. The serving
    rule holds on every served card, and after a calm month nothing is left stranded."""
    rng = random.Random(seed)
    start = datetime(2026, 10, 20, tzinfo=timezone.utc)
    clock = [start]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    violations, served, last = [], [0], [None]

    def drive(sid, careless=True):
        last[0] = sid
        while (step := session.next_step(conn, sid)) is not None:
            served[0] += 1
            if not rule_ok(conn, step):
                violations.append((clock[0], step))
            if step["kind"] != "question":
                continue
            if careless and rng.random() < 0.05:
                return  # the app dies with the question open
            miss = careless and rng.random() < 0.3
            aid = session.submit(
                conn, sid, step["step_id"], "no idea" if miss else right(conn, step)
            )["attempt_id"]
            session.drain()
            if careless and rng.random() < 0.05:
                session.set_grade(conn, aid, rng.choice(["again", "good"]))
            if (
                careless and rng.random() < 0.05
            ):  # quits midway: ends it, or just leaves
                if rng.random() < 0.5:
                    session.end(conn, sid)
                return

    def start_session(section=None):
        replaces = last[0] if last[0] and rng.random() < 0.5 else None
        return session.start(conn, replaces=replaces, section=section)

    def day_of(day, careless):
        cap = rng.choice([100, 100, 8, 3]) if careless else 100
        monkeypatch.setattr(session, "DAILY_REVIEW_CAP", cap)
        # A full day leaves the budget out of it; a careless one gives it almost no room.
        monkeypatch.setattr(session, "BUDGET_START", 10**6 if cap == 100 else 1)
        hours = sorted(rng.uniform(0, 24) for _ in range(rng.randint(1, 3)))
        for i, hour in enumerate(hours if careless else [12]):
            clock[0] = start + timedelta(days=day, hours=hour)
            if careless and i == 0 and day % 5 == 0:  # read on
                ch = reading.view(conn, book["id"])["bookmark"]
                reading.move_bookmark(conn, book["id"], min(ch + 6, 61))
            for s in reading.view(conn, book["id"])["sections"]:
                if s["break"]:
                    drive(start_session(s["section_id"]), careless)
            drive(start_session(), careless)

    for day in range(70):
        day_of(day, careless=True)
    for day in range(70, 100):
        day_of(day, careless=False)
    assert violations == []
    assert served[0] > 300
    view = reading.view(conn, book["id"])
    assert view["bookmark"] == 61 and not any(s["break"] for s in view["sections"])
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND served_at IS NULL"
        ).fetchone()[0]
        == 0
    )
    assert all(
        reading._unfinished(conn, s["section_id"]) == 0 for s in view["sections"]
    )


def test_no_endpoint_shows_a_raw_chapter_token(http, conn, book, monkeypatch):
    """Every response, and every text sent to the model or Whisper, has its {ch:N} and
    {vol:} tokens rendered."""

    def call(*args):
        status, out = http(*args)
        assert not TOKEN.search(json.dumps(out)), (args, out)
        return status, out

    sent = []
    monkeypatch.setattr(
        speech,
        "whisper",
        lambda samples, prompt: sent.append(prompt) or [segment(" right")],
    )
    ask = llm.ask
    monkeypatch.setattr(
        llm, "ask", lambda p, search=False: sent.append(p) or ask(p, search)
    )
    bid = book["id"]
    ch6 = conn.execute(
        "SELECT id FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()[0]
    call("GET", "/books")
    call("POST", f"/books/{bid}/bookmark", {"chapter": 6})
    sid = call("POST", "/sessions", {"section": section(conn, 0)})[1]["session_id"]
    while not (step := call("POST", f"/sessions/{sid}/next")[1]).get("done"):
        if step["kind"] != "question":
            continue
        if step["card_id"] == ch6:
            assert step["prompt"].startswith("By the end of Vol. I, ch. 6")
            assert (
                call(
                    "POST", f"/steps/{step['step_id']}/confusing", {"reason": "unclear"}
                )[0]
                == 200
            )
            assert (
                call(
                    "POST",
                    f"/steps/{step['step_id']}/transcribe",
                    wav(2.0),
                    {"Content-Type": "audio/wav"},
                )[0]
                == 200
            )
        aid = call(
            "POST",
            f"/sessions/{sid}/attempts",
            {"step_id": step["step_id"], "answer": right(conn, step)},
        )[1]["attempt_id"]
        session.drain()
        call("GET", f"/attempts/{aid}")
        if step["card_id"] == ch6:
            assert (
                call(
                    "POST", f"/steps/{step['step_id']}/confusing", {"reason": "unknown"}
                )[0]
                == 200
            )
            call("POST", f"/attempts/{aid}/grade", {"grade": "good"})
            conn.execute(
                "UPDATE attempts SET grade_status = 'failed', final = NULL WHERE id"
                " = ?",
                (aid,),
            )
            conn.commit()
            assert call("GET", "/attempts?needs_grade=1")[1]["attempts"]
            conn.execute(
                "UPDATE attempts SET grade_status = 'done', final = 3 WHERE id = ?",
                (aid,),
            )
            conn.commit()
    # The card learned: passing reviews on three separate days.
    for days in (3, 10, 30):
        store.record_review(
            conn,
            ch6,
            session.Rating.Good,
            "right",
            at=store.now() + timedelta(days=days),
        )
    assert [c["prompt"] for c in call("GET", "/progress")[1]["learned"]] == [
        "By the end of Vol. I, ch. 6, what about Elizabeth has Darcy started to notice?"
    ]
    call("POST", f"/sessions/{sid}/end", {})
    assert len(sent) >= 3 and not any(TOKEN.search(p) for p in sent)


def test_books_over_http(http, conn, book):
    call = http
    status, out = call("GET", "/books")
    assert status == 200 and out["books"][0]["title"] == "Pride and Prejudice"
    status, out = call("POST", f"/books/{book['id']}/bookmark", {"chapter": 6})
    assert status == 200 and out["bookmark_label"] == "Vol. I, ch. 6"
    assert out["passed"] == [section(conn, 0)]
    assert call("GET", "/books")[1]["books"][0]["bookmark"] == 6
    assert call("POST", f"/books/{book['id']}/bookmark", {"chapter": "6"})[0] == 400
    assert call("POST", "/books/99/bookmark", {"chapter": 6})[0] == 404
    assert call("POST", "/sessions", {"section": section(conn, 2)})[0] == 409
    status, out = call("POST", "/sessions", {"section": section(conn, 0)})
    assert status == 201
    status, step = call("POST", f"/sessions/{out['session_id']}/next")
    assert status == 200 and step["role"] == "line_finish" and step["type"] == "free"


def test_bookmark_join_and_started_over_http(http, conn, book):
    call = http
    assert call("GET", "/books")[1]["books"][0]["started"] is False
    assert (
        call("POST", f"/books/{book['id']}/bookmark", {"chapter": 6, "join": "yes"})[0]
        == 400
    )
    # The app's first pick, inside section 2: joins past section 1 alone, with no break.
    status, out = call(
        "POST", f"/books/{book['id']}/bookmark", {"chapter": 6, "join": True}
    )
    assert (
        status == 200 and out["passed"] == [section(conn, 0)] and out["started"] is True
    )
    assert out["sections"][0]["joined"] and not out["sections"][0]["break"]
    assert out["sections"][1]["break"]  # the section he reads next offers its guesses
    assert (
        logs(conn) == 0
        and conn.execute(
            "SELECT count(*) FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE b.section_id"
            " = ? AND b.role != 'preview' AND c.due IS NULL",
            (section(conn, 0),),
        ).fetchone()[0]
        == 0
    )
    # Once a section is passed, join changes nothing: section 2 gets its break.
    out = call("POST", f"/books/{book['id']}/bookmark", {"chapter": 12, "join": True})[
        1
    ]
    assert out["passed"] == [section(conn, 1)] and not out["sections"][1]["joined"]
    assert out["sections"][1]["break"]
    # Back to 0: still started, so the app knows a bookmark was set.
    out = call("POST", f"/books/{book['id']}/bookmark", {"chapter": 0})[1]
    assert out["bookmark"] == 0 and out["started"] is True
    assert call("GET", "/books")[1]["books"][0]["started"] is True


def test_not_started_posts_chapter_0_and_leaves_setup(http, conn, book):
    status, out = http("POST", f"/books/{book['id']}/bookmark", {"chapter": 0})
    assert status == 200 and out["started"] is True and out["passed"] == []
    assert out["bookmark"] == 0 and not any(s["passed"] for s in out["sections"])
    assert http("GET", "/books")[1]["books"][0]["started"] is True


def test_without_join_one_section_still_runs_its_break(conn, book):
    view = reading.move_bookmark(conn, book["id"], 6)
    assert not view["sections"][0]["joined"] and view["sections"][0]["break"]


def test_the_serving_rule_reads_the_imports_reveals_graph(conn, book):
    assert set(reading.reveals(conn)) == books.reveals(conn)
    implied = {
        (a, b)
        for a, b in books.reveals(conn)
        if reading.role(conn, a) in ("line_who", "line_why")
        and reading.role(conn, b) == "line_finish"
    }
    assert implied and books.reveals(conn) - implied  # the content's own pairs too


def info(conn, card):
    return conn.execute(
        "SELECT b.*, c.kind, s.idx, s.last_ch FROM book_cards b JOIN cards c"
        " ON c.id = b.card_id JOIN book_sections s ON s.id = b.section_id"
        " WHERE b.card_id = ?",
        (card,),
    ).fetchone()


def content_pair(conn):
    """A pair the content lists (not a line's who or why card over its finish card) whose
    revealer the break's role order would ask first: recall before a who card, say. Both
    are break cards, in a section after the first."""
    for card, other in sorted(books.reveals(conn)):
        a, b = info(conn, card), info(conn, other)
        if (
            all(
                r["role"] in reading.ORDER
                and not (r["role"] == "recall" and r["kind"] == "mc")
                for r in (a, b)
            )
            and a["idx"] > 0
            and (reading.ORDER.index(a["role"]) < reading.ORDER.index(b["role"]))
        ):
            return card, other, a
    raise AssertionError("the content lists no such pair")


def test_a_content_pair_is_held_in_a_break_and_in_later_reviews(
    conn, book, fake, monkeypatch
):
    monkeypatch.setattr(session, "BUDGET_START", 10**6)  # many breaks in one day
    clock = [datetime(2026, 10, 20, tzinfo=timezone.utc)]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    card, other, row = content_pair(conn)
    reading.move_bookmark(conn, book["id"], 6)
    run(conn, session.start(conn, section=section(conn, 0)))
    reading.move_bookmark(conn, book["id"], row["last_ch"])
    steps = run(conn, session.start(conn, section=row["section_id"]))
    asked = [s.get("card_id") for s in steps]
    assert asked.index(other) < asked.index(
        card
    )  # out of role order: the revealed first
    assert all(s["ok"] for s in steps) and order_ok(conn, steps)
    # Later reviews: the revealer due first still waits for the card it reveals.
    run(conn, session.start(conn))  # the multiple-choice recall cards, out of the way
    day = clock[0] + timedelta(days=30)
    conn.execute(
        "UPDATE cards SET due = ? WHERE due IS NOT NULL",
        ((day + timedelta(days=365)).isoformat(),),
    )
    set_due(conn, day, other)
    set_due(conn, day - timedelta(minutes=30), card)
    clock[0] = day + timedelta(minutes=10)
    assert card in reading.held_back(conn)
    steps = run(conn, session.start(conn))
    assert [s.get("card_id") for s in steps][:2] == [other, card]
    assert all(s["ok"] for s in steps)


def test_the_guesses_step_waits_for_the_cards_a_guess_answer_reveals(conn, book, fake):
    run(conn, session.start(conn, section=section(conn, 0)), lambda c, s: "a guess")
    preview = conn.execute(
        "SELECT card_id FROM book_cards WHERE section_id = ? AND role ="
        " 'preview' ORDER BY card_id",
        (section(conn, 0),),
    ).fetchone()[0]
    _, who, _ = line(conn)
    conn.execute(
        "INSERT INTO book_card_reveals VALUES (?,?)", (preview, who)
    )  # say #50 kept one
    conn.commit()
    reading.move_bookmark(conn, book["id"], 6)
    steps = run(conn, session.start(conn, section=section(conn, 0)))
    order = [s.get("card_id") or s["kind"] for s in steps]
    assert order.index(who) < order.index("guesses")
    assert all(s["ok"] for s in steps)
    assert not reading.view(conn, book["id"])["sections"][0]["break"]


def test_a_pair_into_a_multiple_choice_recall_card_waits_only_in_reviews(
    conn, book, fake, monkeypatch
):
    """The break never asks multiple-choice recall (they join reviews after it), so there
    the card revealing one is asked; once in reviews, it waits for it like any other."""
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    sec = section(conn, 0)
    free, mc = (
        conn.execute(
            "SELECT b.card_id FROM book_cards b JOIN cards c ON c.id ="
            " b.card_id WHERE b.section_id = ? AND b.role = 'recall' AND c.kind"
            " = ? ORDER BY b.card_id",
            (sec, kind),
        ).fetchone()[0]
        for kind in ("free", "mc")
    )
    conn.execute("INSERT INTO book_card_reveals VALUES (?,?)", (free, mc))
    conn.commit()
    reading.move_bookmark(conn, book["id"], 6)
    steps = run(conn, session.start(conn, section=sec))
    assert (
        free in [s.get("card_id") for s in steps]
        and reading._unfinished(conn, sec) == 0
    )
    assert store.get_card(conn, mc)["due"]  # the break finished: it joined reviews
    clock[0] += timedelta(days=60)  # both due: the free recall card waits for the pick
    assert free in reading.held_back(conn)
    asked = [s.get("card_id") for s in run(conn, session.start(conn))]
    assert asked.index(mc) < asked.index(free)


def test_a_summary_waits_until_every_card_of_its_section_is_answered(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    for _ in range(3):
        step = session.next_step(conn, sid)
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    assert reading.view(conn, book["id"])["sections"][0]["summary"] is None  # mid-break
    run(conn, sid)
    view = reading.view(conn, book["id"])["sections"][0]
    assert (
        not view["break"] and view["summary"] is None
    )  # its pick recall cards unanswered
    mc = conn.execute(
        "SELECT count(*) FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE"
        " b.section_id = ? AND b.role = 'recall' AND c.kind = 'mc'",
        (section(conn, 0),),
    ).fetchone()[0]
    sid = session.start(conn)
    for _ in range(mc - 1):
        step = session.next_step(conn, sid)
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    assert reading.view(conn, book["id"])["sections"][0]["summary"] is None  # one left
    run(conn, sid)
    assert reading.view(conn, book["id"])["sections"][0]["summary"] == books.render(
        book,
        conn.execute(
            "SELECT summary FROM book_sections WHERE id = ?", (section(conn, 0),)
        ).fetchone()[0],
    )


def test_a_one_letter_edit_to_a_tokenized_prompt_keeps_tokens_and_schedule(
    http, conn, book
):
    card = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()
    store.record_review(conn, card["id"], session.Rating.Good, "")
    fsrs = store.get_card(conn, card["id"])["fsrs_card"]
    shown = reading.shown(conn, card)["prompt"]
    assert "Vol. I, ch. 6" in shown and "Elizabeth" in shown
    status, out = http(
        "POST",
        f"/cards/{card['id']}",
        {"prompt": shown.replace("Elizabeth", "elizabeth")},
    )
    assert status == 200 and out["reset"] is False
    now = store.get_card(conn, card["id"])
    assert now["prompt"] == card["prompt"].replace(
        "Elizabeth", "elizabeth"
    )  # {ch:6} kept
    assert now["fsrs_card"] == fsrs
    assert reading.shown(conn, now)["prompt"].startswith("By the end of Vol. I, ch. 6,")


@pytest.mark.parametrize(
    "numbering, seven, later",
    [
        ("volumes", "Vol. I, ch. 7", "Vol. II, ch. 1"),
        ("straight", "Chapter 7", "Chapter 24"),
    ],
)
def test_an_edit_to_another_chapter_label_stores_its_token(
    http, conn, book, numbering, seven, later
):
    conn.execute("UPDATE books SET numbering = ?", (numbering,))
    conn.commit()
    card = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()
    shown = reading.shown(conn, card)["prompt"]
    edit = shown.replace(
        books.chapter(dict(book) | {"numbering": numbering}, 6), f"{seven} (or {later})"
    )
    assert http("POST", f"/cards/{card['id']}", {"prompt": edit})[0] == 200
    assert store.get_card(conn, card["id"])["prompt"].startswith(
        "By the end of {ch:7} (or {ch:24}),"
    )


@pytest.mark.parametrize(
    "numbering, beyond",
    [("volumes", "Vol. III, ch. 20 or Vol. IV, ch. 1"), ("straight", "Chapter 62")],
)
def test_a_chapter_label_past_the_book_is_left_as_typed(
    http, conn, book, numbering, beyond
):
    conn.execute("UPDATE books SET numbering = ?", (numbering,))
    conn.commit()
    card = conn.execute(
        "SELECT * FROM cards WHERE prompt LIKE 'By the end of {ch:6}%'"
    ).fetchone()
    edit = reading.shown(conn, card)["prompt"].replace(
        books.chapter(dict(book) | {"numbering": numbering}, 6), beyond
    )
    assert http("POST", f"/cards/{card['id']}", {"prompt": edit})[0] == 200
    assert store.get_card(conn, card["id"])["prompt"].startswith(
        f"By the end of {beyond},"
    )


def first_line_due_alone(conn, book, clock):
    """Section 1's break and its pick recall cards done; then every card due in a year
    except the first key line's. Returns (finish, who, why)."""
    reading.move_bookmark(conn, book["id"], 6)
    run(conn, session.start(conn, section=section(conn, 0)))
    run(conn, session.start(conn))
    conn.execute(
        "UPDATE cards SET due = ? WHERE due IS NOT NULL",
        ((clock[0] + timedelta(days=365)).isoformat(),),
    )
    conn.commit()
    return line(conn)


def test_a_revealing_card_left_open_is_not_served_again_once_held(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    finish, who, _ = first_line_due_alone(conn, book, clock)
    t = clock[0] + timedelta(days=30)
    set_due(conn, t, who)
    set_due(conn, t + timedelta(hours=1), finish)
    clock[0] = t + timedelta(minutes=10)
    sid = session.start(conn)
    assert session.next_step(conn, sid)["card_id"] == who  # left open, unanswered
    clock[0] = t + timedelta(hours=2)  # its finish card came due: it holds the who card
    step = session.next_step(conn, sid)
    assert step["card_id"] == finish
    session.submit(conn, sid, step["step_id"], "right")
    session.drain()
    assert session.next_step(conn, sid)["card_id"] == who


def test_an_answer_landing_while_its_held_card_is_reclaimed_stays_on_its_step(
    conn, book, fake, monkeypatch
):
    """Another request answers the open card right after next_step saw it unanswered and
    before it reclaims it: the step and its answer are kept, never deleted, so no reused
    step id carries the answer to another card."""
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    finish, who, _ = first_line_due_alone(conn, book, clock)
    t = clock[0] + timedelta(days=30)
    set_due(conn, t, who)
    set_due(conn, t + timedelta(hours=1), finish)
    clock[0] = t + timedelta(minutes=10)
    sid = session.start(conn)
    open_step = session.next_step(conn, sid)
    assert open_step["card_id"] == who
    clock[0] = t + timedelta(hours=2)  # its finish card came due: it holds the who card
    other, real, fired = store.connect(), reading.held_back, []

    def racing(c):  # next_step asks this right after reading "no attempt"
        if not fired:
            fired.append(
                session.submit(other, sid, open_step["step_id"], "right")["attempt_id"]
            )
            session.drain()
        return real(c)

    monkeypatch.setattr(reading, "held_back", racing)
    session.next_step(conn, sid)
    monkeypatch.setattr(reading, "held_back", real)
    att = conn.execute("SELECT * FROM attempts WHERE id = ?", (fired[0],)).fetchone()
    assert att["step_id"] == open_step["step_id"]
    assert (
        conn.execute(
            "SELECT card_id FROM steps WHERE id = ?", (att["step_id"],)
        ).fetchone()[0]
        == who
    )


@pytest.mark.parametrize("retry", [False, True])
def test_two_next_calls_on_a_held_open_card_serve_one_step(
    conn, book, fake, monkeypatch, retry
):
    """Another next call reclaims the held open card (deletes it, or releases a retry) and
    serves the next card right after this one saw the card open: this call serves that same
    step, never a deleted one or a second card."""
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    finish, who, _ = first_line_due_alone(conn, book, clock)
    t = clock[0] + timedelta(days=30)
    set_due(conn, t, who)
    set_due(conn, t + timedelta(hours=1), finish)
    clock[0] = t + timedelta(minutes=10)
    sid = session.start(conn)
    open_step = session.next_step(conn, sid)
    assert open_step["card_id"] == who
    if retry:
        conn.execute(
            "UPDATE steps SET retry = 1, queued_at_serial = 0 WHERE id = ?",
            (open_step["step_id"],),
        )
    # A later step row elsewhere, so a deleted step's id isn't simply reused.
    conn.execute(
        "INSERT INTO steps (session_id, kind, card_id, served_at, done_at) VALUES"
        " (NULL, 'question', ?, ?, ?)",
        (finish, t.isoformat(), t.isoformat()),
    )
    conn.commit()
    clock[0] = t + timedelta(hours=2)  # its finish card came due: it holds the who card
    other, real, first = store.connect(), reading.held_back, []

    def racing(c):  # this call has seen the card open; the other one runs to the end
        if not first:
            first.append(None)
            first[0] = session.next_step(other, sid)
        return real(c)

    monkeypatch.setattr(reading, "held_back", racing)
    step = session.next_step(conn, sid)
    monkeypatch.setattr(reading, "held_back", real)
    assert first[0]["card_id"] == finish
    assert (step["step_id"], step["card_id"]) == (first[0]["step_id"], finish)
    assert [
        r[0]
        for r in conn.execute(
            "SELECT id FROM steps WHERE session_id = ? AND"
            " served_at IS NOT NULL AND done_at IS NULL",
            (sid,),
        )
    ] == [step["step_id"]]


def held_open_card(conn, book, monkeypatch, before=lambda finish: None):
    """A who card left open in a normal session, then held: its finish card came due.
    `before(finish)` runs just before the who card is served. Returns (clock, session, the
    open step, finish card, who card)."""
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    finish, who, _ = first_line_due_alone(conn, book, clock)
    t = clock[0] + timedelta(days=30)
    set_due(conn, t, who)
    set_due(conn, t + timedelta(hours=1), finish)
    clock[0] = t + timedelta(minutes=10)
    sid = session.start(conn)
    before(finish)
    step = session.next_step(conn, sid)
    assert step["card_id"] == who
    clock[0] = t + timedelta(hours=2)
    assert who in reading.held_back(conn)
    return clock, sid, step, finish, who


def on_first_held_back(monkeypatch, racer):
    """Run `racer` inside the next held_back call: a next call's check that its open card
    is held, before it takes the write lock."""
    real, fired = reading.held_back, []

    def hook(c):
        if not fired:
            fired.append(1)
            racer()
        return real(c)

    monkeypatch.setattr(reading, "held_back", hook)


def fresh_session(conn):
    """A session started on another device, without session.start's recovery, which would
    reclaim the held card's idle session."""
    now = store.now().isoformat()
    with conn:
        return conn.execute(
            "INSERT INTO sessions (created_at, last_seen_at) VALUES (?,?)", (now, now)
        ).lastrowid


def open_in(conn, sid):
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT id, card_id FROM steps WHERE session_id = ? AND served_at IS NOT NULL AND"
            " done_at IS NULL",
            (sid,),
        )
    ]


def test_a_late_answer_to_a_taken_back_card_is_refused_not_given_to_another(
    conn, book, fake, monkeypatch
):
    clock, sid, x, finish, who = held_open_card(conn, book, monkeypatch)
    y = session.next_step(
        store.connect(), sid
    )  # another tab takes x back, serves finish
    assert y["card_id"] == finish and y["step_id"] != x["step_id"]
    with pytest.raises(LookupError) as e:  # the answer typed for x, landing late
        session.submit(store.connect(), sid, x["step_id"], "an answer to the who card")
    assert not isinstance(e.value, session.Answered)
    assert (
        conn.execute(
            "SELECT count(*) FROM attempts WHERE step_id IN (?,?)",
            (x["step_id"], y["step_id"]),
        ).fetchone()[0]
        == 0
    )
    assert open_in(conn, sid) == [(y["step_id"], finish)]


def test_another_session_never_gets_a_taken_back_steps_id(
    conn, book, fake, monkeypatch
):
    def open_elsewhere(
        finish,
    ):  # the finish card open on another device: who stays held
        with conn:  # served before the who card, so the who card's step has the top id
            conn.execute(
                "INSERT INTO steps (session_id, kind, card_id, served_at) VALUES"
                " (?, 'question', ?, ?)",
                (fresh_session(conn), finish, store.now().isoformat()),
            )

    clock, sid, x, finish, who = held_open_card(conn, book, monkeypatch, open_elsewhere)
    assert x["step_id"] == conn.execute("SELECT max(id) FROM steps").fetchone()[0]
    other = store.add_card(
        conn, "How do rooks move?", "Along ranks and files.", "test", idea_units=["it"]
    )
    conn.execute(
        "UPDATE cards SET fsrs_card = ? WHERE id = ?",
        (Card(due=clock[0]).to_json(), other),
    )
    conn.commit()
    s3, got = fresh_session(conn), {}

    def racer():
        got["a"] = session.next_step(
            store.connect(), sid
        )  # takes x back, nothing to serve
        set_due(conn, clock[0] - timedelta(minutes=1), other)
        got["s3"] = session.next_step(
            store.connect(), s3
        )  # another session serves a card

    on_first_held_back(monkeypatch, racer)
    late = session.next_step(conn, sid)
    assert got["a"] is None and late is None
    assert got["s3"]["card_id"] == other and got["s3"]["step_id"] != x["step_id"]
    assert (
        open_in(conn, s3) == [(got["s3"]["step_id"], other)]
        and open_in(conn, sid) == []
    )


def test_three_next_calls_on_a_held_open_card_never_crash(
    conn, book, fake, monkeypatch
):
    """F sees the held card open and waits; A takes it back and serves the next card; E
    sees that card open; F then goes on. All three serve the one step."""
    clock, sid, x, finish, who = held_open_card(conn, book, monkeypatch)
    real_held, real_serial = reading.held_back, session._serial
    f_in, f_go, f_late, f_resume = (threading.Event() for _ in range(4))
    seen = {"F": 0, "Fs": 0, "E": 0}

    def held(c):
        name = threading.current_thread().name
        if name == "F" and not seen["F"]:
            seen["F"] = 1
            f_in.set()
            f_go.wait(10)
        if name == "E" and not seen["E"]:
            seen["E"] = 1
            out = real_held(c)
            f_go.set()
            f_late.wait(10)
            return out
        return real_held(c)

    def serial(c, s):
        if threading.current_thread().name == "F":
            seen["Fs"] += 1
            if seen["Fs"] == 2:  # F has taken its decision
                f_late.set()
                f_resume.wait(10)
        return real_serial(c, s)

    monkeypatch.setattr(reading, "held_back", held)
    monkeypatch.setattr(session, "_serial", serial)
    res = {}

    def run(name):
        try:
            res[name] = session.next_step(store.connect(), sid)
        except Exception as e:  # noqa: BLE001
            res[name] = e

    f = threading.Thread(target=run, args=("F",), name="F")
    f.start()
    f_in.wait(10)
    run("A")
    e = threading.Thread(target=run, args=("E",), name="E")
    e.start()
    e.join(10)
    f_resume.set()
    f.join(10)
    assert {
        k: (v["step_id"], v["card_id"]) if isinstance(v, dict) else v
        for k, v in res.items()
    } == {k: (res["A"]["step_id"], finish) for k in "AEF"}
    assert open_in(conn, sid) == [(res["A"]["step_id"], finish)]


def test_two_next_calls_both_return_an_explanation_served_after_a_take_back(
    conn, book, fake, monkeypatch
):
    clock, sid, x, finish, who = held_open_card(conn, book, monkeypatch)
    s2 = fresh_session(conn)
    assert (
        session.next_step(conn, s2)["card_id"] == finish
    )  # open there: nothing due here
    lesson = conn.execute(
        "INSERT INTO lessons (target, context, created_at, status) VALUES"
        " ('t', 'c', ?, 'ready')",
        (store.now().isoformat(),),
    ).lastrowid
    other = store.add_card(
        conn, "How do rooks move?", "Along ranks and files.", "test", idea_units=["it"]
    )
    conn.execute(
        "INSERT INTO steps (lesson_id, pos, kind, body) VALUES (?, 0, 'explain',"
        " 'Rooks move straight.')",
        (lesson,),
    )
    conn.execute(
        "INSERT INTO steps (lesson_id, pos, kind, card_id) VALUES (?, 1, 'question',"
        " ?)",
        (lesson, other),
    )
    conn.commit()
    got = {}
    on_first_held_back(
        monkeypatch, lambda: got.update(a=session.next_step(store.connect(), sid))
    )
    late = session.next_step(conn, sid)
    assert got["a"]["kind"] == "explain"
    assert (late["step_id"], late["kind"]) == (got["a"]["step_id"], "explain")


def test_next_on_a_session_replaced_meanwhile_serves_nothing(
    conn, book, fake, monkeypatch
):
    clock, sid, x, finish, who = held_open_card(conn, book, monkeypatch)
    got = {}
    on_first_held_back(
        monkeypatch,
        lambda: got.update(new=session.start(store.connect(), replaces=sid)),
    )
    assert session.next_step(conn, sid) is None
    assert open_in(conn, sid) == []
    assert session.next_step(conn, got["new"])["card_id"] == finish


def test_a_revealing_card_left_open_in_a_resumed_break_waits(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["role"] != "line_who":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    clock[0] += timedelta(days=30)  # back to the same break, its who card still open
    steps = run(conn, sid)
    assert steps[0]["role"] == "line_finish" and steps[0]["card_id"] != step["card_id"]
    assert all(s["ok"] for s in steps)
    assert step["card_id"] in [s.get("card_id") for s in steps]
    assert not reading.view(conn, book["id"])["sections"][0]["break"]


def test_a_break_resumed_in_the_same_session_asks_its_own_due_finish_cards(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    sid = session.start(conn, section=sec)
    while reading.role(conn, reading._left(conn, sec, sid)[0]) != "line_who":
        step = session.next_step(conn, sid)
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    clock[0] += timedelta(
        days=30
    )  # every finish card, asked in this session, due again
    steps = run(conn, sid)
    roles = [s["role"] for s in steps]
    assert roles[:3] == ["line_finish"] * 3 and all(s["ok"] for s in steps)
    assert roles.count("line_who") == roles.count("line_why") == 3
    assert not reading.view(conn, book["id"])["sections"][0]["break"]


def test_a_removed_cards_waiting_retry_is_not_served(tmp_path, conn, book, fake):
    from test_books import edited

    reading.move_bookmark(conn, book["id"], 6)
    concept = conn.execute(
        "SELECT card_id, item FROM book_cards WHERE section_id = ? AND role"
        " = 'concept' ORDER BY card_id",
        (section(conn, 0),),
    ).fetchone()
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["card_id"] != concept[0]:
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.submit(conn, sid, step["step_id"], "no idea")
    session.drain()
    session.end(conn, sid)
    session.recover(conn)
    assert (
        conn.execute(
            "SELECT count(*) FROM steps WHERE retry = 1 AND served_at IS NULL AND"
            " card_id = ?",
            (concept[0],),
        ).fetchone()[0]
        == 1
    )

    def remove(b):
        s = b["sections"][0]
        s["concepts"] = [c for c in s["concepts"] if f"concept-{c['id']}" != concept[1]]
        s["reveals"] = [
            e for e in s["reveals"] if concept[1] not in (e["card"], e["reveals"])
        ]

    books.import_book(conn, edited(tmp_path, remove))
    assert reading.role(conn, concept[0]) is None  # unlinked
    est = session.estimate(conn)
    assert concept[0] not in [s.get("card_id") for s in run(conn, session.start(conn))]
    assert est["review_minutes"] == 0
    books.import_book(conn, CONTENT)  # put back: its retry is served again
    assert concept[0] in [s.get("card_id") for s in run(conn, session.start(conn))]


def own(conn, sec):
    """The section's cards its break asks: every part but guesses and pick recall."""
    return {
        r[0]
        for r in conn.execute(
            "SELECT b.card_id FROM book_cards b JOIN cards c ON c.id = b.card_id WHERE"
            f" b.section_id = ? AND b.role IN ({','.join('?' * len(reading.ORDER))}) AND NOT"
            " (b.role = 'recall' AND c.kind = 'mc')",
            (sec, *reading.ORDER),
        )
    }


def test_the_words_step_comes_once_after_every_card_of_each_section(
    conn, book, fake, monkeypatch
):
    """ "Any words you marked?" shows the book's sentences, which could give a card's answer
    away: in every section's break it comes once, after all of the section's own cards
    (held ones too) and before the next section's guesses."""
    monkeypatch.setattr(session, "BUDGET_START", 10**6)  # many breaks in one day
    for idx, s in enumerate(reading.view(conn, book["id"])["sections"]):
        reading.move_bookmark(conn, book["id"], s["last_ch"])  # one section at a time
        sec = section(conn, idx)
        steps = run(conn, session.start(conn, section=sec))
        roles = [st["role"] for st in steps]
        assert roles.count("words") == 1, idx
        at = roles.index("words")
        before = {st.get("card_id") for st in steps[:at]}
        assert own(conn, sec) <= before, idx  # every card of its own came first
        assert all(r == "preview" for r in roles[at + 1 :]), idx
        assert steps[at]["body"] == "" and "card_id" not in steps[at]
        assert not reading.view(conn, book["id"])["sections"][idx]["break"]


def test_the_words_step_survives_a_resumed_break(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    sid = session.start(conn, section=sec)
    while (step := session.next_step(conn, sid))["kind"] != "words":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    # Open on screen, kept across a relaunch, until he moves on from it.
    assert (
        conn.execute(
            "SELECT kind FROM steps WHERE session_id = ? AND served_at IS NOT NULL AND done_at IS"
            " NULL",
            (sid,),
        ).fetchone()[0]
        == "words"
    )
    # The app dies on it: the session it ends was never moved on from, so it comes again.
    sid = session.start(conn, replaces=sid, section=sec)
    assert reading.view(conn, book["id"])["sections"][0]["break"]
    step = session.next_step(conn, sid)
    assert step["kind"] == "words"
    assert session.next_step(conn, sid)["role"] == "preview"  # moved on: done
    sid = session.start(conn, replaces=sid, section=sec)
    assert [s["role"] for s in run(conn, sid)] == ["preview"] * 4  # no words again


def test_a_break_ended_before_its_words_step_offers_it_once(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    sid = session.start(conn, section=sec)
    for _ in range(4):  # part of the way: finish and recall cards
        step = session.next_step(conn, sid)
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.end(conn, sid)
    session.recover(conn)
    roles = [s["role"] for s in run(conn, session.start(conn, section=sec))]
    assert roles.count("words") == 1 and roles.index("words") == len(roles) - 5


def words_in_order(conn, steps, sec, where=""):
    """One words step, after every card of the section's own, retries included, and
    before every guess question of the next section."""
    roles = [s["role"] for s in steps]
    assert roles.count("words") == 1, where
    at = roles.index("words")
    mine = own(conn, sec)
    assert mine <= {s.get("card_id") for s in steps[:at]}, where
    assert not mine & {s.get("card_id") for s in steps[at + 1 :]}, where
    assert "preview" not in roles[:at] and set(roles[at + 1 :]) <= {"preview"}, where
    assert reading._unfinished(conn, sec) == 0, where


def test_a_missed_last_card_is_retried_before_the_words_step(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    last = max(c for c in own(conn, sec) if reading.role(conn, c) == "concept")
    missed = []

    def answer(conn, step):
        if step["card_id"] == last and not missed:
            missed.append(step["step_id"])
            return "no idea"
        return right(conn, step)

    steps = run(conn, session.start(conn, section=sec), answer)
    assert missed
    retry = next(s for s in steps if s.get("card_id") == last and s["retry"])
    assert steps.index(retry) < [s["role"] for s in steps].index("words")
    words_in_order(conn, steps, sec)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_with_misses_the_words_step_still_follows_every_own_card(
    conn, book, fake, seed, monkeypatch
):
    """All 11 sections, a fifth of the answers missed: every break serves its words step
    after its own cards and their retries, and before the next section's guesses."""
    monkeypatch.setattr(session, "BUDGET_START", 10**6)  # many breaks in one day
    rng = random.Random(seed)

    def answer(conn, step):
        if reading.role(conn, step["card_id"]) != "preview" and rng.random() < 0.2:
            return "no idea"
        return right(conn, step)

    for idx, s in enumerate(reading.view(conn, book["id"])["sections"]):
        reading.move_bookmark(conn, book["id"], s["last_ch"])
        sec = section(conn, idx)
        steps = run(conn, session.start(conn, section=sec), answer)
        words_in_order(conn, steps, sec, f"seed {seed}, section {idx}")


def test_two_live_breaks_of_a_section_serve_one_words_step(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    a = session.start(conn, section=sec)
    while (step := session.next_step(conn, a))["kind"] != "words":
        session.submit(conn, a, step["step_id"], right(conn, step))
        session.drain()
    b = session.start(conn, section=sec)
    assert (
        session.next_step(conn, b) is None
    )  # a has it open: b waits, no guesses either
    assert session.next_step(conn, a)["role"] == "preview"  # moved on from it in a
    assert session.next_step(conn, b)["role"] == "preview"


def test_every_break_shows_its_guesses_after_all_its_recall(
    conn, book, fake, monkeypatch
):
    """A guess's answer may give a free-recall card away; some recall cards wait for the
    cards they reveal, so the guesses step waits for every recall card."""
    monkeypatch.setattr(session, "BUDGET_START", 10**6)  # many breaks in one day
    run(conn, session.start(conn, section=section(conn, 0)), lambda c, s: "my guess")
    later = 0
    for idx, s in enumerate(reading.view(conn, book["id"])["sections"]):
        reading.move_bookmark(conn, book["id"], s["last_ch"])
        roles = [
            st["role"]
            for st in run(conn, session.start(conn, section=section(conn, idx)))
        ]
        assert "guesses" in roles, idx
        assert "recall" not in roles[roles.index("guesses") :], idx
        later += roles.index("guesses") > roles.index("line_who")  # a held recall card
    assert later >= 1


def test_a_break_offer_names_what_is_left(conn, book, fake):
    reading.move_bookmark(conn, book["id"], 6)
    parts = lambda: reading.view(conn, book["id"])["sections"][0]["parts"]  # noqa: E731
    assert parts() == [
        "line_finish",
        "recall",
        "line_who",
        "line_why",
        "concept",
        "words",
    ]
    sid = session.start(conn, section=section(conn, 0))
    while (step := session.next_step(conn, sid))["kind"] != "words":
        session.submit(conn, sid, step["step_id"], right(conn, step))
        session.drain()
    session.end(conn, sid)
    assert parts() == [
        "words"
    ]  # only "any words you marked?": not recall and key lines
    sid = session.start(conn, section=section(conn, 0))
    assert session.next_step(conn, sid)["kind"] == "words"
    assert session.next_step(conn, sid)["role"] == "preview"
    assert parts() == ["preview"]  # the next section's guesses


def test_a_words_step_left_in_an_idle_session_doesnt_hide_the_break(
    conn, book, fake, monkeypatch
):
    clock = [store.now()]
    monkeypatch.setattr(store, "now", lambda: clock[0])
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    a = session.start(conn, section=sec)
    while (step := session.next_step(conn, a))["kind"] != "words":
        session.submit(conn, a, step["step_id"], right(conn, step))
        session.drain()
    sections = lambda: reading.view(conn, book["id"])["sections"]  # noqa: E731
    assert not sections()[0]["break"]  # open in a live break: taken
    clock[0] += session.STALE_AFTER + timedelta(
        minutes=1
    )  # the app abandoned, not ended
    assert sections()[0]["break"] and sections()[0]["parts"] == ["words"]
    b = session.start(conn, section=sec)
    assert session.next_step(conn, b)["kind"] == "words"


def test_a_break_that_serves_nothing_says_it_is_waiting(http, conn, book, fake):
    """'Break done' only once its words step is past: a break blocked by another live
    break's words step, or by a grade on its way, is waiting."""
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    a = session.start(conn, section=sec)
    while (step := session.next_step(conn, a))["kind"] != "words":
        session.submit(conn, a, step["step_id"], right(conn, step))
        session.drain()
    b = http("POST", "/sessions", {"section": sec})[1]["session_id"]
    status, out = http("POST", f"/sessions/{b}/next")
    assert status == 200 and out["done"] and out["break_waiting"]
    assert session.next_step(conn, a)["role"] == "preview"  # moved on from words in a
    assert http("POST", f"/sessions/{b}/next")[1]["role"] == "preview"
    while (step := session.next_step(conn, b)) is not None:
        session.submit(conn, b, step["step_id"], "my guess")
    assert http("POST", f"/sessions/{b}/next")[1] == {
        "done": True,
        "break_waiting": False,
    } | session.estimate(conn)
    # A normal session is never waiting.
    s = http("POST", "/sessions", {})[1]["session_id"]
    run(conn, s)  # its multiple-choice recall cards, due now
    assert "break_waiting" not in http("POST", f"/sessions/{s}/next")[1]


def test_a_break_restarted_before_its_last_grades_land_is_waiting(
    conn, book, fake, monkeypatch
):
    reading.move_bookmark(conn, book["id"], 6)
    sec = section(conn, 0)
    spawn = session._spawn_grade
    monkeypatch.setattr(
        session, "_spawn_grade", lambda conn, aid: False
    )  # grading slow
    a = session.start(conn, section=sec)
    while (step := session.next_step(conn, a)) is not None:
        session.submit(conn, a, step["step_id"], right(conn, step))
    assert reading.waiting(conn, a)  # every card answered, grades on their way
    b = session.start(conn, replaces=a, section=sec)
    assert session.next_step(conn, b) is None and reading.waiting(conn, b)
    monkeypatch.setattr(session, "_spawn_grade", spawn)
    session.recover(conn)  # the grades land
    session.drain()
    assert session.next_step(conn, b)["kind"] == "words"
