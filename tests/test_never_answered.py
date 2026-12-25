"""Cards never answered in Learn come after the others, shown before they are asked (issue 137)."""

import itertools
import json
import threading
import time
import urllib.error
import urllib.request
from datetime import timedelta

import pytest
from fsrs import Card, Rating, Scheduler

from learn import grading, lessons, reading, session, store, streak, taps

EXACT = Scheduler(
    desired_retention=0.9,
    learning_steps=(),
    relearning_steps=(),
    enable_fuzzing=False,
)


@pytest.fixture(autouse=True)
def no_fuzz(monkeypatch):
    monkeypatch.setattr(store, "scheduler", EXACT)
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(0))  # cards read at once


@pytest.fixture
def call(conn, fake):
    from learn import api

    server = api.make_server(port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(method, path, body=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}{path}",
            method=method,
            headers={"Content-Type": "application/json"} if method == "POST" else {},
            data=None if body is None else json.dumps(body).encode(),
        )
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    yield call
    server.shutdown()
    server.server_close()


def due_card(conn, prompt, origin="import", days=60, answer="A", **fields):
    """A due card whose one review log is of `origin`. More days: served earlier."""
    cid = store.add_card(conn, prompt, answer, "test", idea_units=["u"], **fields)
    at = store.now() - timedelta(days=days)
    store.record_review(conn, cid, Rating.Good, "", at=at, origin=origin)
    return cid


def advance(conn, sid, given="right"):
    """One step served, and answered if it asks: ("show" or "ask", its card's prompt)."""
    step = session.next_step(conn, sid)
    if step is None:
        return None
    if step["kind"] == "question":
        session.submit(conn, sid, step["step_id"], given)
        session.drain()
        return "ask", step["prompt"]
    cid = conn.execute(
        "SELECT card_id FROM steps WHERE id = ?", (step["step_id"],)
    ).fetchone()[0]
    return ("show", store.get_card(conn, cid)["prompt"]) if cid else ("lesson", "")


def play(conn, sid, steps=30):
    out = []
    while len(out) < steps and (step := advance(conn, sid)):
        out.append(step)
    return out


def state(conn, table):
    return [tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]


def test_answered_cards_come_first_then_new_ones_are_shown_and_asked(conn, fake):
    for n in range(5):  # the lowest predicted recall in the deck
        due_card(conn, f"new {n}", days=100 - n)
    for n, origin in enumerate(("lesson", "review", "drill", "port")):
        due_card(conn, f"old {n}", origin, days=50 - n)
    assert play(conn, session.start(conn)) == [
        *(("ask", f"old {n}") for n in range(4)),
        *(("show", f"new {n}") for n in range(4)),
        *(("ask", f"new {n}") for n in range(4)),
        ("show", "new 4"),
        ("ask", "new 4"),
    ]


def test_a_shown_card_is_asked_after_the_gap_ahead_of_due_cards(conn, fake):
    due_card(conn, "new")
    sid = session.start(conn)
    assert advance(conn, sid) == ("show", "new")
    for n in range(5):
        due_card(conn, f"old {n}", "lesson", days=50 - n)
    assert [p for _, p in play(conn, sid)] == [
        *("old 0", "old 1", "old 2"),
        "new",
        *("old 3", "old 4"),
    ]


def test_lesson_cards_fill_the_gap(conn, fake):
    lessons.create(conn, "t")
    due_card(conn, "new")
    kinds = play(conn, session.start(conn), 5)
    assert kinds[0] == ("show", "new") and kinds[4] == ("ask", "new")
    assert ("ask", "new") not in kinds[:4]


@pytest.mark.parametrize("others", [0, 5])
def test_a_card_shown_in_an_ended_session_is_asked_in_a_later_one(conn, fake, others):
    due_card(conn, "new")
    sid = session.start(conn)
    assert advance(conn, sid) == ("show", "new")
    session.end(conn, sid)
    for n in range(others):
        due_card(conn, f"old {n}", "lesson", days=50 - n)
    steps = play(conn, session.start(conn))
    assert ("show", "new") not in steps
    assert steps.index(("ask", "new")) == min(others, session.RETRY_GAP)


def test_a_question_left_open_after_showing_is_asked_again_not_shown(conn, fake):
    due_card(conn, "new")
    sid = session.start(conn)
    advance(conn, sid)
    step = session.next_step(conn, sid)
    assert session.next_step(conn, sid)["step_id"] == step["step_id"]
    assert play(conn, session.start(conn, replaces=sid)) == [("ask", "new")]


def test_two_next_calls_at_once_serve_the_same_card(conn, fake, monkeypatch):
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid = session.start(conn)
    both, touch = threading.Barrier(2, timeout=10), session._touch

    def together(conn, sid):  # neither has served a card when both have started
        touch(conn, sid)
        both.wait()

    monkeypatch.setattr(session, "_touch", together)
    got = []

    def move_on():
        own = store.connect()
        got.append(session.next_step(own, sid)["step_id"])
        own.close()

    threads = [threading.Thread(target=move_on) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(got) == 2 and len(set(got)) == 1
    assert conn.execute("SELECT count(*) FROM steps").fetchone()[0] == 1


def test_a_next_call_right_after_a_card_is_shown_gets_it_again(
    conn, fake, call, monkeypatch
):
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]

    def move_on():
        return call("POST", f"/sessions/{sid}/next", {})[1]

    first = move_on()
    at[0] += timedelta(milliseconds=900)  # an overlapping call, or a quick retry
    again = move_on()
    assert (again["step_id"], again["body"]) == (first["step_id"], first["body"])
    assert conn.execute("SELECT count(*) FROM steps").fetchone()[0] == 1
    at[0] += timedelta(milliseconds=100)
    assert move_on()["step_id"] != first["step_id"]


def test_a_card_is_shown_from_when_the_write_lock_is_held(conn, fake, monkeypatch):
    """A slow writer must not use up the second in which a call repeats the card."""
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid, pick = session.start(conn), session._pick

    def waited(conn, sid):  # the call started five seconds before it got the lock
        at[0] += timedelta(seconds=5)
        return pick(conn, sid)

    monkeypatch.setattr(session, "_pick", waited)
    first = session.next_step(conn, sid)
    assert session.next_step(conn, sid)["step_id"] == first["step_id"]


def test_a_clock_set_back_does_not_repeat_a_shown_card(conn, fake, monkeypatch):
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid = session.start(conn)
    first = session.next_step(conn, sid)
    at[0] -= timedelta(minutes=5)
    assert session.next_step(conn, sid)["step_id"] != first["step_id"]


def next_leaving(call, sid, **body):
    status, step = call("POST", f"/sessions/{sid}/next", body)
    assert status == 200, step
    return step


def served(conn):
    return conn.execute(
        "SELECT count(*) FROM steps WHERE served_at IS NOT NULL"
    ).fetchone()[0]


@pytest.mark.parametrize("first", [True, False], ids=["first call", "later call"])
def test_a_stall_between_two_next_calls_at_once_serves_one_card(
    conn, call, monkeypatch, first
):
    """Both calls are sent at once, and the database holds one up for over a second."""
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    for n in range(4):
        due_card(conn, f"new {n}", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    leaving = None if first else next_leaving(call, sid, leaving=None)["step_id"]
    session.drain()
    monkeypatch.setattr(taps, "write", lambda *_: None)  # only the two calls connect
    before = served(conn)
    real, order = store.connect, itertools.count()
    both, replied = threading.Barrier(2, timeout=10), threading.Event()

    def connect(path=None):
        turn = next(order)
        both.wait()
        if turn:
            assert replied.wait(10)
            time.sleep(1.1)
        return real(path)

    monkeypatch.setattr(store, "connect", connect)
    got = []

    def move_on():
        got.append(next_leaving(call, sid, leaving=leaving)["step_id"])
        replied.set()

    threads = [threading.Thread(target=move_on) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    monkeypatch.setattr(store, "connect", real)
    assert len(got) == 2 and len(set(got)) == 1
    assert served(conn) == before + 1
    assert next_leaving(call, sid, leaving=got[0])["step_id"] not in (got[0], leaving)


def test_a_next_call_after_a_lost_reply_gets_the_card_it_missed(
    conn, call, monkeypatch
):
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    leaving, seen = None, []
    for n in range(3):  # every reply is lost, and he tries again a minute later
        lost = next_leaving(call, sid, leaving=leaving)
        for _ in range(2):
            at[0] += timedelta(minutes=1)
            assert next_leaving(call, sid, leaving=leaving) == lost
        assert served(conn) == n + 1
        seen.append(lost["body"].split("\n")[0])
        leaving = lost["step_id"]
    assert seen == ["new 0", "new 1", "new 2"]
    # A client that names its card moves on at once: no second to wait.
    asked = next_leaving(call, sid, leaving=leaving)
    assert asked["kind"] == "question"
    assert next_leaving(call, sid, leaving=leaving)["step_id"] == asked["step_id"]


def test_a_late_duplicate_does_not_move_on_from_an_answered_card(conn, call):
    for n in range(3):
        due_card(conn, f"old {n}", "lesson", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]

    def answer(step):
        body = {"step_id": step["step_id"], "answer": "right"}
        assert call("POST", f"/sessions/{sid}/attempts", body)[0] == 201
        session.drain()

    first = next_leaving(call, sid, leaving=None)
    answer(first)
    second = next_leaving(call, sid, leaving=first["step_id"])
    answer(second)
    late = next_leaving(call, sid, leaving=first["step_id"])
    assert late["step_id"] == second["step_id"] and served(conn) == 2
    moved = "SELECT moved_on_at FROM attempts WHERE step_id = ?"
    assert conn.execute(moved, (second["step_id"],)).fetchone()[0] is None
    third = next_leaving(call, sid, leaving=second["step_id"])
    assert third["card_id"] not in (first["card_id"], second["card_id"])


def test_a_page_loaded_again_after_an_answer_moves_on(conn, call):
    for n in range(2):
        due_card(conn, f"old {n}", "lesson", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    first = next_leaving(call, sid, leaving=None)
    assert next_leaving(call, sid, leaving=None)["step_id"] == first["step_id"]
    body = {"step_id": first["step_id"], "answer": "right"}
    call("POST", f"/sessions/{sid}/attempts", body)
    session.drain()
    assert next_leaving(call, sid, leaving=None)["step_id"] != first["step_id"]


def test_a_client_that_names_no_card_moves_on_after_a_second(conn, call, monkeypatch):
    monkeypatch.setattr(session, "SHOWN_AGAIN", timedelta(seconds=1))
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    first = next_leaving(call, sid)
    assert next_leaving(call, sid)["step_id"] == first["step_id"]
    at[0] += timedelta(seconds=1)
    assert next_leaving(call, sid)["step_id"] != first["step_id"]


def test_the_step_served_last_is_known_when_the_clock_goes_back(
    conn, call, monkeypatch
):
    at = [store.now()]
    monkeypatch.setattr(store, "now", lambda: at[0])
    for n in range(4):
        due_card(conn, f"new {n}", days=60 - n)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    leaving, seen = None, []
    for _ in range(4):
        step = next_leaving(call, sid, leaving=leaving)
        assert next_leaving(call, sid, leaving=leaving) == step
        seen.append(leaving := step["step_id"])
        at[0] -= timedelta(minutes=5)
    assert len(set(seen)) == 4


@pytest.mark.parametrize("leaving", ["1", 1.0, True, 0, -1, 2**63, [1]])
def test_leaving_must_be_a_step_id(conn, call, leaving):
    due_card(conn, "new")
    sid = call("POST", "/sessions", {})[1]["session_id"]
    assert call("POST", f"/sessions/{sid}/next", {"leaving": leaving})[0] == 400
    assert served(conn) == 0


def test_a_shown_card_is_marked_as_no_lesson_text(conn, fake):
    """So the page draws [[ and ]] in its answer instead of reading a glossary link."""
    due_card(conn, "Test a file in bash?", answer="[[ -f file ]]")
    step = session.next_step(conn, session.start(conn))
    assert step["body"].endswith("[[ -f file ]]") and step["lesson"] is False


def first_answer(conn, given):
    """Show, ask and answer a new card, and move on so its grade applies."""
    cid = due_card(conn, "new")
    sid = session.start(conn)
    advance(conn, sid)
    step = session.next_step(conn, sid)
    aid = session.submit(conn, sid, step["step_id"], given)["attempt_id"]
    session.drain()
    session.end(conn, sid)
    session.recover(conn)
    assert session.feedback(conn, aid)["applied"]
    return cid, aid


def assert_as_if_new(conn, cid, aid, rating):
    at = store.datetime.fromisoformat(session._attempt(conn, aid)["received_at"])
    want, _ = EXACT.review_card(Card(due=at), rating, at)
    row = store.get_card(conn, cid)
    got = Card.from_json(row["fsrs_card"])
    assert (got.stability, got.difficulty) == (want.stability, want.difficulty)
    assert (got.state, got.due) == (want.state, want.due)
    assert row["due"] == want.due.isoformat()
    logs = conn.execute(
        "SELECT origin, rating FROM review_logs WHERE card_id = ? ORDER BY id", (cid,)
    ).fetchall()
    assert [tuple(r) for r in logs] == [
        ("import", Rating.Good),
        ("review", rating),
    ]


@pytest.mark.parametrize(
    "given, first, then",
    [
        ("right", Rating.Good, Rating.Again),
        ("wrong", Rating.Again, Rating.Good),
        ("right", Rating.Good, Rating.Easy),
        ("wrong", Rating.Again, Rating.Hard),
    ],
)
def test_the_first_answer_schedules_as_if_new_and_so_does_an_override(
    conn, fake, given, first, then
):
    cid, aid = first_answer(conn, given)
    assert_as_if_new(conn, cid, aid, first)
    for rating in (then, first, then):
        assert session.set_grade(conn, aid, rating.name.lower())["rescheduled"]
        assert_as_if_new(conn, cid, aid, rating)


def test_undoing_the_first_answer_restores_the_card_and_it_schedules_as_new(conn, fake):
    cid = due_card(conn, "new")
    before = tuple(store.get_card(conn, cid))
    _, log = store.record_review(conn, cid, Rating.Again, "x")
    assert store.undo_review(conn, log)
    assert tuple(store.get_card(conn, cid)) == before
    at = store.now()
    card, _ = store.record_review(conn, cid, Rating.Good, "x", at=at)
    want, _ = EXACT.review_card(Card(due=at), Rating.Good, at)
    assert (card.stability, card.due) == (want.stability, want.due)
    # The second real answer builds on the first, as ever.
    later = card.due
    want, _ = EXACT.review_card(card, Rating.Good, later)
    card, _ = store.record_review(conn, cid, Rating.Good, "x", at=later)
    assert (card.stability, card.due) == (want.stability, want.due)


def test_showing_changes_no_card_review_or_statistic(conn, fake):
    for n in range(3):
        due_card(conn, f"new {n}", days=60 - n)
    path = store.db_path_of(conn)
    conn.close()
    conn = store.connect(path)  # a database that already held these cards
    tables = {t: state(conn, t) for t in ("cards", "review_logs", "attempts")}

    def stats():
        return (
            session.reviews_due(conn),
            session.question_seconds(conn),
            session.budget(conn),
            session.forecast(conn),
            streak.today_status(conn),
            streak.progress(conn),
        )

    before, sid = stats(), session.start(conn)
    for _ in range(3):
        assert session.next_step(conn, sid)["kind"] == "explain"
    assert stats() == before
    assert session._reviews_served_today(conn) == 0
    assert session.next_step(conn, sid)["kind"] == "question"
    assert tables == {t: state(conn, t) for t in tables}
    conn.close()


def test_shown_cards_do_not_use_the_daily_cap(conn, fake, monkeypatch):
    monkeypatch.setattr(session, "DAILY_REVIEW_CAP", 2)
    for n in range(5):
        due_card(conn, f"new {n}", days=60 - n)
    sid = session.start(conn)
    assert play(conn, sid) == [
        *(("show", f"new {n}") for n in range(4)),
        ("ask", "new 0"),
        ("ask", "new 1"),
    ]
    assert session._reviews_served_today(conn) == 2


def test_one_card_sessions_and_upcoming_skip_cards_never_shown(conn, call):
    new = due_card(conn, "new")
    until = (store.now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    upcoming = lambda: [
        c["card_id"]
        for c in call("GET", f"/reviews/upcoming?until={until}&limit=30")[1]["cards"]
    ]

    def single():
        body = {"single": True, "card_id": new}
        sid = call("POST", "/sessions", body)[1]["session_id"]
        return sid, call("POST", f"/sessions/{sid}/next", {})[1]

    assert upcoming() == [] and single()[1]["done"]
    old = due_card(conn, "old", "lesson")
    assert upcoming() == [old] and single()[1]["card_id"] == old
    conn.execute("UPDATE sessions SET ended_at = created_at")
    conn.execute("DELETE FROM cards WHERE id = ?", (old,))
    conn.commit()

    sid = call("POST", "/sessions", {})[1]["session_id"]
    assert call("POST", f"/sessions/{sid}/next", {})[1]["kind"] == "explain"
    call("POST", f"/sessions/{sid}/end", {})
    assert upcoming() == [new]
    sid, step = single()
    assert (step["kind"], step["card_id"]) == ("question", new)
    call(
        "POST",
        f"/sessions/{sid}/attempts",
        {"step_id": step["step_id"], "answer": "right"},
    )
    session.drain()
    assert call("POST", f"/sessions/{sid}/next", {})[1]["done"]


def test_upcoming_skips_a_never_shown_card_that_comes_due_later(conn, fake):
    cid = store.add_approved_card(conn, "new", "A", "test")
    old = store.add_card(conn, "old", "A", "test")
    store.record_review(conn, old, Rating.Good, "", origin="lesson")
    until = store.now() + timedelta(days=60)
    assert cid not in [c["card_id"] for c in session.upcoming(conn, until, 30)]
    assert [c["card_id"] for c in session.upcoming(conn, until, 30)] == [old]


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "free"},
        {"kind": "exact"},
        {"kind": "mc", "options": ["x < `y` & *z*", "no"]},
    ],
)
def test_the_shown_step_is_an_explanation_and_the_question_hides_the_answer(
    conn, call, fields
):
    answer = "x < `y` & *z*"
    due_card(conn, "Which <b>one</b>?", answer=answer, **fields)
    sid = call("POST", "/sessions", {})[1]["session_id"]
    shown = call("POST", f"/sessions/{sid}/next", {})[1]
    assert shown["kind"] == "explain"
    assert shown["body"] == f"Which <b>one</b>?\n\nAnswer: {answer}"
    asked = call("POST", f"/sessions/{sid}/next", {})[1]
    assert asked["kind"] == "question" and not asked["retry"]
    asked.pop("options", None)  # a pick's options hold the answer, unmarked
    assert "body" not in asked and "answer" not in asked
    assert answer not in json.dumps(asked)


def test_i_dont_get_this_works_on_a_shown_card(conn, call, fake):
    due_card(conn, "What is Q?", answer="It is R.")
    sid = call("POST", "/sessions", {})[1]["session_id"]
    step = call("POST", f"/sessions/{sid}/next", {})[1]["step_id"]
    code, out = call("POST", f"/steps/{step}/confusing", {})
    assert code == 200 and out["sections"]
    more = call("POST", f"/steps/{step}/confusing", {"question": "Why R?"})
    assert more[0] == 200 and more[1]["sections"]
    assert call("POST", f"/sessions/{sid}/next", {})[1]["kind"] == "question"


def test_the_book_rule_holds_a_card_back_from_showing_and_asking(
    conn, fake, monkeypatch
):
    cid, held = due_card(conn, "new"), set()
    monkeypatch.setattr(reading, "held_back", lambda conn: held)
    sid = session.start(conn)
    held.add(cid)
    assert session.next_step(conn, sid) is None
    held.clear()
    assert advance(conn, sid) == ("show", "new")
    held.add(cid)
    assert session.next_step(conn, sid) is None
    held.clear()
    assert advance(conn, sid) == ("ask", "new")
